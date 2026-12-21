"""Capture the catalogue's existing drawing operations as native SVG elements.

The original raster is still drawn for source matching. SVG text uses natural
Arial metrics. The exporter lays out labels without changing letter proportions.
"""

from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess

from lxml import etree
from PIL import Image, ImageColor, ImageDraw, ImageText, ImageFont


SVG = 'http://www.w3.org/2000/svg'
REGISTRY = {}
SOURCES = {}
_new, _open, _draw = Image.new, Image.open, ImageDraw.Draw
_save, _convert, _resize, _crop = Image.Image.save, Image.Image.convert, Image.Image.resize, Image.Image.crop
_rotate, _paste, _copy = Image.Image.rotate, Image.Image.paste, Image.Image.copy


def element(tag, **attributes):
    return etree.Element('{'+SVG+'}'+tag, {key.replace('_','-'):str(value) for key,value in attributes.items() if value is not None})


def colour(value):
    if value is None:
        return 'none'
    if isinstance(value, str):
        return value
    if isinstance(value, int):
        return f'rgb({value},{value},{value})'
    return '#'+''.join(f'{int(v):02x}' for v in value[:3])


def key(image):
    image.load()
    rgb=image._new(image.im.convert('RGB'))
    return sha256(str(rgb.size).encode()+rgb.tobytes()).hexdigest()


def vector(image):
    result=getattr(image,'_tlv_svg',None)
    if result is None:
        result=REGISTRY.get(key(image))
        if result is not None:
            image._tlv_svg=deepcopy(result)
            result=image._tlv_svg
    if result is None:
        result=element('svg',width=image.width,height=image.height,viewBox=f'0 0 {image.width} {image.height}')
        result.append(element('missing',source=getattr(image,'filename','unregistered image')))
        image._tlv_svg=result
    return result


def new(mode,size,color=0):
    image=_new(mode,size,color)
    group=element('svg',width=size[0],height=size[1],viewBox=f'0 0 {size[0]} {size[1]}')
    transparent=isinstance(color,tuple) and len(color)==4 and color[3]==0
    if color is not None and not transparent:
        group.append(element('rect',width=size[0],height=size[1],fill=colour(color)))
    image._tlv_svg=group
    return image


def open_image(fp,*args,**kwargs):
    image=_open(fp,*args,**kwargs)
    known=SOURCES.get(str(fp))
    if known is not None:
        image._tlv_svg=deepcopy(known)
    else:
        saved=REGISTRY.get(key(image))
        if saved is not None:
            image._tlv_svg=deepcopy(saved)
    return image


def save(image,fp,*args,**kwargs):
    result=_save(image,fp,*args,**kwargs)
    if getattr(image,'_tlv_svg',None) is not None:
        REGISTRY[key(image)]=deepcopy(image._tlv_svg)
    return result


def convert(image,*args,**kwargs):
    result=_convert(image,*args,**kwargs)
    result._tlv_svg=deepcopy(vector(image))
    return result


def copy(image):
    result=_copy(image)
    result._tlv_svg=deepcopy(vector(image))
    return result


def resize(image,size,*args,**kwargs):
    result=_resize(image,size,*args,**kwargs)
    group=element('svg',width=size[0],height=size[1],viewBox=f'0 0 {image.width} {image.height}',preserveAspectRatio='none')
    group.append(deepcopy(vector(image)))
    result._tlv_svg=group
    return result


def crop(image,box=None):
    result=_crop(image,box)
    x,y,_,_=box or (0,0,image.width,image.height)
    group=element('svg',width=result.width,height=result.height,viewBox=f'{x} {y} {result.width} {result.height}')
    group.append(deepcopy(vector(image)))
    result._tlv_svg=group
    return result


def rotate(image,angle,*args,**kwargs):
    result=_rotate(image,angle,*args,**kwargs)
    assert angle==90 and kwargs.get('expand'),(angle,kwargs)
    group=element('svg',width=result.width,height=result.height,viewBox=f'0 0 {result.width} {result.height}')
    rotated=element('g',transform=f'matrix(0 -1 1 0 0 {image.width})')
    rotated.append(deepcopy(vector(image)))
    group.append(rotated)
    result._tlv_svg=group
    return result


def paste(image,other,box=None,mask=None):
    before=vector(image)
    if isinstance(other,Image.Image):
        source=deepcopy(vector(other))
        x,y=(box or (0,0))[:2]
        placed=element('g',transform=f'translate({x} {y})')
        placed.append(source)
    else:
        x,y,right,bottom=box
        placed=element('rect',x=x,y=y,width=right-x,height=bottom-y,fill=colour(other))
    result=_paste(image,other,box,mask)
    before.append(placed)
    return result


class Drawing:
    def __init__(self,image,*args,**kwargs):
        self.base=_draw(image,*args,**kwargs)
        self.raster_text=self.base.text
        self.image=image

    def __getattr__(self,name):
        return getattr(self.base,name)

    def add(self,tag,**attrs):
        vector(self.image).append(element(tag,**attrs))

    def rectangle(self,xy,fill=None,outline=None,width=1):
        self.base.rectangle(xy,fill,outline,width)
        x,y,right,bottom=xy
        self.add('rect',x=x,y=y,width=right-x,height=bottom-y,fill=colour(fill),stroke=colour(outline),stroke_width=width)

    def rounded_rectangle(self,xy,radius=0,fill=None,outline=None,width=1,**kwargs):
        self.base.rounded_rectangle(xy,radius,fill,outline,width,**kwargs)
        x,y,right,bottom=xy
        self.add('rect',x=x,y=y,width=right-x,height=bottom-y,rx=radius,fill=colour(fill),stroke=colour(outline),stroke_width=width)

    def ellipse(self,xy,fill=None,outline=None,width=1):
        self.base.ellipse(xy,fill,outline,width)
        x,y,right,bottom=xy
        self.add('ellipse',cx=(x+right)/2,cy=(y+bottom)/2,rx=(right-x)/2,ry=(bottom-y)/2,fill=colour(fill),stroke=colour(outline),stroke_width=width)

    def polygon(self,xy,fill=None,outline=None,width=1):
        self.base.polygon(xy,fill,outline,width)
        points=' '.join(f'{x},{y}' for x,y in xy)
        self.add('polygon',points=points,fill=colour(fill),stroke=colour(outline),stroke_width=width,stroke_linejoin='round')

    def line(self,xy,fill=None,width=0,joint=None):
        self.base.line(xy,fill,width,joint)
        pairs=xy if isinstance(xy[0],(tuple,list)) else list(zip(xy[::2],xy[1::2]))
        self.add('polyline',points=' '.join(f'{x},{y}' for x,y in pairs),fill='none',stroke=colour(fill),stroke_width=max(1,width),stroke_linejoin='round')

    def text(self,xy,text,fill=None,font=None,anchor=None,**kwargs):
        if '\n' in str(text):
            return self.multiline_text(xy,text,fill,font,anchor=anchor,**kwargs)
        self.raster_text(xy,text,fill,font,anchor,**kwargs)
        anchor=anchor or 'la'
        family,style=font.getname()
        filename='arial'+('bi' if 'Bold' in style and 'Italic' in style else 'bd' if 'Bold' in style else 'i' if 'Italic' in style else '')+'.ttf'
        natural_font=ImageFont.truetype(str(Path('C:/Windows/Fonts')/filename),font.size)
        left,top,_,_=natural_font.getbbox(str(text),anchor=anchor)
        base_left,base_top,_,_=natural_font.getbbox(str(text),anchor='ls')
        x,y=xy[0]+left-base_left,xy[1]+top-base_top
        node=element('text',x=x,y=y,fill=colour(fill),font_family='Arial',font_size=font.size,
                     font_weight='bold' if 'Bold' in style else 'normal',font_style='italic' if 'Italic' in style else None)
        node.text=str(text)
        vector(self.image).append(node)

    def multiline_text(self,xy,text,fill=None,font=None,anchor=None,spacing=4,align='left',**kwargs):
        layout=ImageText.Text(str(text),font,spacing=spacing)
        for line in layout._split(xy,anchor,align):
            self.text((line.x,line.y),line.text,fill,font,line.anchor,**kwargs)


def register_svg(png,svg,width=None,height=None):
    root=etree.fromstring(Path(svg).read_bytes()) if isinstance(svg,(str,Path)) else deepcopy(svg)
    if width is not None:
        root.set('width',str(width))
        root.set('height',str(height))
    SOURCES[str(png)]=root
    with _open(png) as image:
        REGISTRY[key(image)]=deepcopy(root)


def capture_html_vectors(directory,node,sharp,keys):
    """Preserve native chart SVGs and lay out their surrounding HTML keys."""
    runner=r'''
const {chromium}=require(process.argv[1]);
const {pathToFileURL}=require('node:url');
const fs=require('node:fs');
(async()=>{
 const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true,
  args:['--disable-background-networking','--disable-component-update','--no-first-run']});
 try{
  const page=await browser.newPage({viewport:{width:800,height:1100},offline:true});
  for(const file of process.argv.slice(2)){
   await page.goto(pathToFileURL(file).href);
   await page.evaluate(()=>document.fonts.ready);
   const svg=await page.evaluate(()=>{
    const NS='http://www.w3.org/2000/svg';
    const box=document.querySelector('main > figure');
    const area=box.getBoundingClientRect();
    const root=document.createElementNS(NS,'svg');
    root.setAttribute('xmlns',NS);
    root.setAttribute('width',Math.ceil(area.width));root.setAttribute('height',Math.ceil(area.height));
    root.setAttribute('viewBox',`0 0 ${area.width} ${area.height}`);
    function put(tag,attrs){const e=document.createElementNS(NS,tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,v);root.append(e);return e;}
    function walk(el){
     const cs=getComputedStyle(el),r=el.getBoundingClientRect();
     if(cs.display==='none'||cs.visibility==='hidden'||!r.width||!r.height)return;
     if(el.namespaceURI===NS){
      const copy=el.cloneNode(true),original=[el,...el.querySelectorAll('*')],clones=[copy,...copy.querySelectorAll('*')];
      for(let i=0;i<original.length;i++){
       const c=getComputedStyle(original[i]);
       for(const k of ['fill','stroke','stroke-width','stroke-linecap','stroke-linejoin','stroke-dasharray','stroke-dashoffset','font-size','font-weight','font-style','font-family','text-anchor','dominant-baseline','opacity'])
        clones[i].style.setProperty(k,c.getPropertyValue(k));
      }
      copy.setAttribute('x',r.x-area.x);copy.setAttribute('y',r.y-area.y);
      copy.setAttribute('width',r.width);copy.setAttribute('height',r.height);root.append(copy);return;
     }
     if(cs.writingMode.startsWith('vertical')){
      const x=r.x-area.x+r.width/2,y=r.y-area.y+r.height/2;
      const n=put('text',{x,y,fill:cs.color,'font-family':'Arial','font-size':parseFloat(cs.fontSize),
       'font-weight':cs.fontWeight,'text-anchor':'middle','dominant-baseline':'middle',transform:`rotate(-90 ${x} ${y})`});
      n.textContent=el.textContent;return;
     }
     if(cs.backgroundColor!=='rgba(0, 0, 0, 0)'&&cs.backgroundColor!=='transparent')
      put('rect',{x:r.x-area.x,y:r.y-area.y,width:r.width,height:r.height,fill:cs.backgroundColor,rx:parseFloat(cs.borderTopLeftRadius)||0});
     if(parseFloat(cs.borderTopWidth)&&cs.borderTopStyle!=='none')
      put('rect',{x:r.x-area.x,y:r.y-area.y,width:r.width,height:r.height,fill:'none',stroke:cs.borderTopColor,'stroke-width':cs.borderTopWidth,rx:parseFloat(cs.borderTopLeftRadius)||0});
     for(const child of el.childNodes){
      if(child.nodeType===1){walk(child);continue;}
      if(child.nodeType!==3||!child.textContent.trim())continue;
      const lines=[];let current=null;
      for(let i=0;i<child.length;i++){
       const range=document.createRange();range.setStart(child,i);range.setEnd(child,i+1);
       const p=range.getBoundingClientRect();
       if(!p.width&&!p.height)continue;
       if(!current||Math.abs(p.y-current.y)>2){current={x:p.x,y:p.y,height:p.height,text:'',right:p.right};lines.push(current);}
       current.text+=child.textContent[i];current.right=p.right;
      }
      for(const line of lines){
       const size=parseFloat(cs.fontSize),n=put('text',{x:line.x-area.x,y:line.y-area.y+(line.height-size)/2+size*.8,
        fill:cs.color,'font-family':'Arial','font-size':size,'font-weight':cs.fontWeight,'font-style':cs.fontStyle});
       n.textContent=line.text;
      }
     }
    }
    walk(box);return new XMLSerializer().serializeToString(root);
   });
   fs.writeFileSync(file.replace(/\.html$/,'.native.svg'),svg);
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
'''
    paths=[Path(directory)/f'{name}.html' for name in keys]
    subprocess.run([str(node),'-e',runner,str(Path(sharp).parent/'playwright'),*map(str,paths)],check=True)
    for path in paths:
        png=path.with_suffix('.png')
        with _open(png) as image:
            register_svg(png,path.with_suffix('.native.svg'),*image.size)


def install():
    Image.new,Image.open,ImageDraw.Draw=new,open_image,Drawing
    Image.Image.save,Image.Image.convert,Image.Image.copy=save,convert,copy
    Image.Image.resize,Image.Image.crop,Image.Image.rotate,Image.Image.paste=resize,crop,rotate,paste


def find(blob):
    with _open(BytesIO(blob)) as image:
        return REGISTRY.get(key(image))

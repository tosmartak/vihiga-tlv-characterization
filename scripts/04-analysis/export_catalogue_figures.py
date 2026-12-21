"""Export every numbered catalogue figure as Arial SVG and 600 dpi PNG."""

from argparse import ArgumentParser
import csv
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import importlib
import subprocess
from copy import deepcopy
import posixpath
from zipfile import ZipFile, ZIP_DEFLATED

from docx import Document
from PIL import Image, ImageFont

from refine_catalogue_exhibits import HTML, HTML_SHA
from reorganize_catalogue import visible
from write_germination_proof import CROPS, OUT, public


def collect_native_drawings(node,sharp):
    import catalogue_vector as vector
    from PIL import Image
    from lxml import etree
    import refine_catalogue_exhibits as refinement

    vector.install()
    original_node=refinement.node_render
    def render_vector(svg,png,node,sharp):
        original_node(svg,png,node,sharp)
        with vector._open(png) as image:
            vector.register_svg(png,svg,*image.size)
    refinement.node_render=render_vector
    original_capture=refinement.capture_original_views
    def capture(html,directory,node,sharp,device_scale=2):
        original_capture(html,directory,node,sharp,device_scale)
        vector.capture_html_vectors(directory,node,sharp,[row[0] for row in refinement.RECOVERED])
    refinement.capture_original_views=capture

    for stage in ('germination','vegetative','inflorescence','fruit','seed','post_harvest','synthesis'):
        module='write_synthesis_proofs' if stage=='synthesis' else 'write_'+stage+'_proof'
        importlib.import_module(module).main()
        print('Captured native drawing operations for',stage,flush=True)
    c49=Document(refinement.WORD)
    missing=[]
    for image,caption in zip(c49.element.body,list(c49.element.body)[1:]):
        ids=image.xpath('.//a:blip/@r:embed')
        if ids and visible(caption).startswith('Figure '):
            if vector.find(c49.part.related_parts[ids[0]].blob) is None:
                missing.append(visible(caption)[:150])
    assert not missing,missing
    refinement.build(node,sharp)
    refinement.build_seed_descriptors(node,sharp)
    refinement.build_field_matrices(node,sharp)
    refinement.build_original_views(node,sharp)
    refinement.build_integrated_checkpoint()
    refinement.build_layout_review()
    folder=OUT/'native-drawings'
    folder.mkdir(exist_ok=True)
    count=0
    for fingerprint,svg in vector.REGISTRY.items():
        (folder/(fingerprint+'.svg')).write_bytes(etree.tostring(svg,encoding='utf-8',xml_declaration=True))
        count+=1
    print('Captured',count,'native drawing records',flush=True)
    cache_sources=sorted([*Path('scripts/04-analysis').glob('write_*.py'),Path('scripts/04-analysis/refine_catalogue_exhibits.py'),
                          Path('scripts/04-analysis/catalogue_vector.py'),*Path('data/external/catalogue').glob('*.docx'),
                          HTML,*OUT.glob('*-evidence.json')])
    cache={str(path.resolve()):sha256(path.read_bytes()).hexdigest() for path in cache_sources}
    (folder/'sources.json').write_text(json.dumps(cache,indent=2),encoding='utf-8')
    return vector


def read_report(path):
    """Read a saved report even when Word has opened it with shared access."""
    try:
        return path.read_bytes()
    except PermissionError:
        import ctypes
        from ctypes import wintypes
        kernel=ctypes.WinDLL('kernel32',use_last_error=True)
        kernel.CreateFileW.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
        kernel.CreateFileW.restype=wintypes.HANDLE
        kernel.ReadFile.argtypes=[wintypes.HANDLE,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(wintypes.DWORD),ctypes.c_void_p]
        kernel.CloseHandle.argtypes=[wintypes.HANDLE]
        handle=kernel.CreateFileW(str(path.resolve()),0x80000000,7,None,3,0,None)
        if handle==ctypes.c_void_p(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        parts=[]
        try:
            while True:
                buffer=ctypes.create_string_buffer(1024*1024)
                count=wintypes.DWORD()
                if not kernel.ReadFile(handle,buffer,len(buffer),ctypes.byref(count),None):
                    raise ctypes.WinError(ctypes.get_last_error())
                if not count.value:
                    break
                parts.append(buffer.raw[:count.value])
        finally:
            kernel.CloseHandle(handle)
        return b''.join(parts)


def report_figures(blob):
    doc=Document(BytesIO(blob))
    rows=[]
    crop='Collection'
    for image,caption in zip(doc.element.body,list(doc.element.body)[1:]):
        text=visible(image)
        if image.xpath('./w:pPr/w:pStyle/@w:val')==['Heading2']:
            if text.startswith('3.10 '):
                crop='Collection'
            for name in CROPS:
                if re.fullmatch(r'3\.[2-9] '+re.escape(public(name)),text):
                    crop=public(name)
        ids=image.xpath('.//a:blip/@r:embed')
        match=re.match(r'^Figure (\d+)  (.*?)(?:  (.*))?$',visible(caption))
        if not ids or not match:
            continue
        assert len(ids)==1
        width,=image.xpath('.//wp:extent/@cx')
        rows.append(dict(number=int(match[1]),title=match[2].rstrip('.'),notes=match[3] or '',
                         crop=crop,blob=doc.part.related_parts[ids[0]].blob,width_inches=int(width)/914400))
    assert [r['number'] for r in rows]==list(range(1,len(rows)+1)), 'Report figure captions must be consecutive and unique.'
    return rows


def write_figure_svg(svg,row,path):
    from lxml import etree
    import catalogue_vector as vector
    root=deepcopy(svg)
    assert not root.xpath('.//*[local-name()="missing" or local-name()="image" or local-name()="foreignObject"]'),row['number']
    viewbox=list(map(float,root.get('viewBox').split()))
    canvas_width,canvas_height=viewbox[2:]
    root.set('width',f'{row["width_inches"]:.9f}in')
    root.set('height',f'{row["width_inches"]*canvas_height/canvas_width:.9f}in')
    root.set('font-family','Arial')
    root.set('role','img')
    title=vector.element('title')
    title.text=f'Figure {row["number"]}. {row["title"]}'
    description=vector.element('desc')
    description.text=row['notes']
    root.insert(0,description)
    root.insert(0,title)
    for style in root.xpath('.//*[local-name()="style"]'):
        if style.text:
            style.text=re.sub(r'Calibri|Cambria|Verdana|Helvetica|sans-serif','Arial',style.text,flags=re.I)
            owner=style.getparent()
            while etree.QName(owner).localname!='svg':
                owner=owner.getparent()
            scope=f'figure-{row["number"]}-style-{len(owner.xpath("preceding::*[local-name()=\"style\"]"))}'
            owner.set('id',scope)
            style.text=re.sub(r'([^{}]+)\{',lambda match:','.join('#'+scope+' '+s.strip() for s in match[1].split(','))+'{',style.text)
    for text in root.xpath('.//*[local-name()="text"]'):
        text.attrib.pop('textLength',None)
        text.attrib.pop('lengthAdjust',None)
        text.set('font-family','Arial')
        existing=text.get('style','')
        text.set('style',existing+';font-family:Arial !important')
    path.write_bytes(etree.tostring(root,encoding='utf-8',xml_declaration=True))
    pixels=(round(row['width_inches']*600),round(row['width_inches']*600*canvas_height/canvas_width))
    assert 0<min(pixels)<=max(pixels)<=20000,(row['number'],pixels)
    return pixels


def render_pngs(folder,rows,node,sharp):
    if not rows:
        return
    runner=r'''
const {chromium}=require(process.argv[1]);
const fs=require('node:fs'),path=require('node:path');
const {pathToFileURL}=require('node:url');
(async()=>{
 const jobs=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
 const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true,
  args:['--disable-background-networking','--disable-component-update','--disable-gpu','--force-color-profile=srgb','--no-first-run']});
 try{
  const page=await browser.newPage({viewport:{width:4200,height:5000},offline:true});
  for(let i=0;i<jobs.length;i++){
   const job=jobs[i];
   // Keep the full capture inside the viewport so lower native SVG labels paint.
   await page.setViewportSize({width:Math.max(4200,job.width+64),height:Math.max(5000,job.height+64)});
   await page.goto(pathToFileURL(job.svg).href);
   await page.evaluate(()=>document.fonts.ready);
   const fonts=await page.evaluate(()=>[...document.querySelectorAll('text')].map(t=>getComputedStyle(t).fontFamily));
   if(fonts.some(f=>!f.startsWith('Arial')))throw new Error('Unexpected font '+job.svg);
   // Decode the SVG at its final image size. Resizing a live nested SVG can leave
   // stale paint layers in Chrome and omit entry labels from high-dpi captures.
   const data=fs.readFileSync(job.svg).toString('base64');
   await page.goto('about:blank');
   await page.setContent(`<html><body style="margin:0"><img style="display:block" width="${job.width}" height="${job.height}" src="data:image/svg+xml;base64,${data}"></body></html>`);
   await page.locator('img').evaluate(el=>el.decode());
   await page.locator('img').first().screenshot({path:job.png,timeout:120000});
   if((i+1)%25===0)console.log('Rendered '+(i+1)+' of '+jobs.length+' figure PNGs');
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
'''
    manifest=folder.parent/'render-jobs.json'
    manifest.write_text(json.dumps(rows),encoding='utf-8')
    subprocess.run([str(node),'-e',runner,str(Path(sharp).parent/'playwright'),str(manifest)],check=True)
    for job in rows:
        path=Path(job['png'])
        with Image.open(path) as original:
            image=original.convert('RGB')
        assert image.size==(job['width'],job['height']),(path,image.size,job)
        image.save(path,dpi=(600,600),optimize=True,compress_level=9)
        with Image.open(path) as saved:
            assert saved.convert('RGB').tobytes()==image.tobytes(),'PNG compression must be lossless.'


def verify_figure_files(folder,index):
    from lxml import etree
    for row in index:
        assert row['SVG'].removesuffix('.svg')==row['PNG'].removesuffix('.png')
        number=int(row['Figure'].split()[1])
        assert row['SVG'].startswith(f'figure-{number:03d}-')
        svg=etree.parse(str(folder/row['SVG']))
        assert not svg.xpath('//*[local-name()="image" or local-name()="foreignObject" or local-name()="missing"]')
        texts=svg.xpath('//*[local-name()="text"]')
        assert texts and all(t.get('font-family')=='Arial' for t in texts)
        assert not svg.xpath('//@textLength|//@lengthAdjust'),'Glyph width fitting is prohibited.'
        assert not any('scale(' in t.get('transform','') for t in texts),'Do not scale letterforms.'
        ids=svg.xpath('//@id')
        assert len(ids)==len(set(ids)),row['SVG']
        with Image.open(folder/row['PNG']) as png:
            assert png.size==(row['PNG width (px)'],row['PNG height (px)'])
            assert all(abs(v-600)<.01 for v in png.info['dpi'])
            assert png.mode=='RGB'
    expected={r[k] for r in index for k in ('SVG','PNG')}
    actual={p.name for p in folder.iterdir() if p.suffix in ('.svg','.png')}
    assert actual==expected,(actual-expected,expected-actual)


def all_figures(report,node,sharp,reuse=False):
    assert sha256(HTML.read_bytes()).hexdigest()==HTML_SHA
    if reuse:
        import catalogue_vector as vector
        from lxml import etree
        folder=OUT/'native-drawings'
        cached=json.loads((folder/'sources.json').read_text(encoding='utf-8'))
        assert all(sha256(Path(path).read_bytes()).hexdigest()==fingerprint for path,fingerprint in cached.items()),'Native drawing inputs changed. Rebuild the cache.'
        for path in folder.glob('*.svg'):
            vector.REGISTRY[path.stem]=etree.fromstring(path.read_bytes())
    else:
        vector=collect_native_drawings(node,sharp)
    blob=read_report(report)
    figures=report_figures(blob)
    destination=OUT/'figures'
    destination.mkdir(exist_ok=True)
    previous={}
    if (destination/'figure-index.csv').is_file():
        with (destination/'figure-index.csv').open(encoding='utf-8-sig',newline='') as stream:
            previous={row['SVG']:row for row in csv.DictReader(stream)}
    missing=[]
    jobs=[]
    index=[]
    for row in figures:
        svg=vector.find(row['blob'])
        if svg is None:
            missing.append(f'Figure {row["number"]}: {row["title"]}')
            continue
        stem=f'figure-{row["number"]:03d}-'+re.sub(r'[^a-z0-9]+','-',row['title'].lower()).strip('-')[:85].rstrip('-')
        svg_path=destination/(stem+'.svg')
        width,height=write_figure_svg(svg,row,svg_path)
        png_path=svg_path.with_suffix('.png')
        prior=previous.get(svg_path.name,{})
        reusable=(prior.get('SVG SHA-256')==sha256(svg_path.read_bytes()).hexdigest() and png_path.is_file()
                  and prior.get('PNG SHA-256')==sha256(png_path.read_bytes()).hexdigest())
        if not reusable:
            jobs.append(dict(svg=str(svg_path),png=str(png_path),width=width,height=height))
        index.append(dict(Figure=f'Figure {row["number"]}',Title=row['title'],Crop=row['crop'],SVG=svg_path.name,PNG=stem+'.png',
                          Font='Arial',**{'PNG dpi':600,'PNG width (px)':width,'PNG height (px)':height,'Caption and interpretation notes':row['notes']},
                          **{'Source Word SHA-256':sha256(blob).hexdigest(),'Source image SHA-256':sha256(row['blob']).hexdigest()}))
    assert not missing,missing
    normalized=word_compatible_svgs(index,destination,node,sharp,natural=True)
    from lxml import etree
    jobs=[]
    for row in index:
        svg_path=destination/row['SVG'];svg_path.write_bytes(normalized[row['SVG']])
        root=etree.fromstring(normalized[row['SVG']]);v=list(map(float,root.get('viewBox').split()))
        width=row['PNG width (px)'];height=round(width*v[3]/v[2]);row['PNG height (px)']=height
        jobs.append(dict(svg=str(svg_path.resolve()),png=str(svg_path.with_suffix('.png').resolve()),width=width,height=height))
    print('Rendering',len(jobs),'changed figures; reusing',len(figures)-len(jobs),'verified PNGs.',flush=True)
    render_pngs(destination,jobs,node,sharp)
    verify_figure_files(destination,index)
    for row in index:
        for kind in ('SVG','PNG'):
            row[kind+' SHA-256']=sha256((destination/row[kind]).read_bytes()).hexdigest()
    with (destination/'figure-index.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(index[0]))
        writer.writeheader()
        writer.writerows(index)
    assert sha256(read_report(report)).digest()==sha256(blob).digest(),'The report changed during export. Recheck numbering.'
    print('Exported',len(figures),'Arial native SVG and 600 dpi PNG pairs from report',sha256(blob).hexdigest(),flush=True)


def word_compatible_svgs(index,figure_folder,node,sharp,natural=False):
    """Resolve SVG styles, optionally rebuilding typography with natural Arial."""
    from lxml import etree
    if natural and all(etree.parse(str(figure_folder/row['SVG'])).getroot().get('data-typography')=='natural-arial-1' for row in index):
        return {row['SVG']:(figure_folder/row['SVG']).read_bytes() for row in index}
    runner=r'''
const {chromium}=require(process.argv[1]);
const fs=require('node:fs'),path=require('node:path');
const {pathToFileURL}=require('node:url');
(async()=>{
 const jobs=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
 const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true,
  args:['--disable-background-networking','--disable-component-update','--no-first-run']});
 try{
  const page=await browser.newPage({viewport:{width:1200,height:1200},offline:true});
  for(const job of jobs){
   await page.goto(pathToFileURL(job.source).href);
   await page.evaluate(()=>document.fonts.ready);
   const result=await page.evaluate(({natural,widthInches})=>{
    const svg=document.documentElement;
    if(natural&&svg.getAttribute('data-typography')==='natural-arial-1')return new XMLSerializer().serializeToString(svg);
    const oldView=[svg.viewBox.baseVal.width,svg.viewBox.baseVal.height];
    const number=v=>Math.round(v*10000)/10000;
    const translate=(el,x,y=0)=>el.setAttribute('transform',`translate(${number(x)} ${number(y)}) `+(el.getAttribute('transform')||''));
    if(natural){
     const topKeys=new Map();
     for(const text of [...svg.children].filter(e=>e.localName==='text')){const symbol=text.previousElementSibling;if(symbol&&['circle','ellipse'].includes(symbol.localName))topKeys.set(text.textContent,getComputedStyle(symbol).fill);}
     for(const text of svg.querySelectorAll('svg text')){
      if(text.ownerSVGElement===svg)continue;
      const symbol=text.previousElementSibling;
      if(topKeys.has(text.textContent)&&symbol&&['circle','ellipse'].includes(symbol.localName)&&getComputedStyle(symbol).fill===topKeys.get(text.textContent)){symbol.remove();text.remove();}
     }
     for(const nested of svg.querySelectorAll('svg')){nested.style.overflow='visible';if(nested.getAttribute('preserveAspectRatio')==='none')nested.setAttribute('preserveAspectRatio','xMinYMin meet');}
     // Preserve the deployed companion's nursery line-style key.
     for(const trace of svg.querySelectorAll('.trace.essunza'))trace.setAttribute('stroke-dasharray','5 3');
     const texts=[...svg.querySelectorAll('text')];
     for(const t of texts){
      if(/scale\(/.test(t.getAttribute('transform')||''))t.removeAttribute('transform');
      const oldWidth=t.hasAttribute('textLength')?Number(t.getAttribute('textLength')):null;
      const anchor=getComputedStyle(t).textAnchor;
      if(oldWidth&&anchor==='start'&&(/^[A-Z0-9.\u2212-]+$/.test(t.textContent.trim())||/^Season \d$/.test(t.textContent.trim()))){
       t.setAttribute('x',Number(t.getAttribute('x')||0)+oldWidth/2);
       t.setAttribute('text-anchor','middle');t.style.textAnchor='middle';
      }
      t.removeAttribute('textLength');t.removeAttribute('lengthAdjust');
      t.style.setProperty('font-family','Arial','important');t.setAttribute('font-family','Arial');
      const cs=getComputedStyle(t),ctm=t.getScreenCTM();
      const points=parseFloat(cs.fontSize)*Math.hypot(ctm.a,ctm.b)*72/96;
      const minimum=t.classList.contains('token')?8.5:9;
      if(points<minimum){t.style.fontSize=(parseFloat(cs.fontSize)*minimum/points)+'px';}
     }
     if(texts.some(t=>t.textContent.trim()==='Seedlings supplied')){
      const boxes=[...svg.querySelectorAll('rect')].filter(e=>getComputedStyle(e).fill==='rgb(255, 255, 255)');
      for(const t of texts){
       const y=Number(t.getAttribute('y')),textBox=t.getBBox(),centre=textBox.x+textBox.width/2,box=boxes.find(e=>{const b=e.getBBox();return y>b.y&&y<b.y+b.height&&centre>b.x&&centre<b.x+b.width;});
       if(box&&!['Seedlings supplied','→'].includes(t.textContent.trim())){const b=box.getBBox();t.setAttribute('x',b.x+b.width/2);t.setAttribute('text-anchor','middle');t.style.textAnchor='middle';}
       if(t.textContent.trim()==='Seedlings supplied'){
        const words=t.textContent,first=words.indexOf(' ')+1;t.textContent='';t.setAttribute('x',390);t.setAttribute('y',316);t.setAttribute('text-anchor','middle');t.style.textAnchor='middle';
        [words.slice(0,first),words.slice(first)].forEach((s,i)=>{const span=document.createElementNS(svg.namespaceURI,'tspan');span.setAttribute('x',390);span.setAttribute('y',316+i*17);span.textContent=s;t.append(span);});
       }
       if(t.textContent.trim()==='→'){t.setAttribute('x',390);t.setAttribute('y',354);t.setAttribute('text-anchor','middle');t.style.textAnchor='middle';}
      }
     }
     // Entry-profile descriptor keys start after the naturally measured heading.
     for(const label of [...svg.children].filter(t=>t.localName==='text'&&Number(t.getAttribute('x'))===10&&parseInt(getComputedStyle(t).fontWeight)>=600&&Number(t.getAttribute('y'))>70)){
      const b=label.getBBox(),row=[...svg.children].filter(e=>e!==label&&e.getBBox&&!['title','desc','style'].includes(e.localName)).filter(e=>{const a=e.getBBox();return a.x>b.x+20&&a.y>=b.y-4&&a.y+a.height<=b.y+b.height+4;});
      if(!row.length)continue;
      const items=[];let item=[],hasText=false;
      for(const e of row){if(e.localName!=='text'&&hasText){items.push(item);item=[];hasText=false;}item.push(e);if(e.localName==='text')hasText=true;}
      if(item.length)items.push(item);let cursor=b.x+b.width+22;
      for(const elements of items){const g=document.createElementNS(svg.namespaceURI,'g');svg.append(g);elements.forEach(e=>g.append(e));const a=g.getBBox();translate(g,cursor-a.x);cursor+=a.width+24;}
     }
     // Taxon and accession are separate lines, with sufficient natural line height.
     for(const panel of [...svg.querySelectorAll('svg')]){
      const children=[...panel.children],labels=children.filter(e=>e.localName==='text'&&Number(e.getAttribute('x'))===3),codes=children.filter(e=>e.localName==='text'&&['EM','ES'].includes(e.textContent));
      if(!labels.length||!codes.length)continue;
      for(let i=1;i<labels.length;i++)if(/^GBK /.test(labels[i].textContent)){
       const a=labels[i-1],b=labels[i],gap=b.getBBox().y-(a.getBBox().y+a.getBBox().height),more=Math.max(0,8-gap);
       if(more){translate(a,0,-more/2);translate(b,0,more/2);}
      }
      const left=Math.min(...codes.map(e=>e.getBBox().x)),need=Math.max(...labels.map(e=>e.getBBox().x+e.getBBox().width))+22,delta=Math.max(0,need-left);
      if(delta){
       for(const e of children){if(!e.getBBox||labels.includes(e)||['style','defs','title','desc'].includes(e.localName))continue;const b=e.getBBox();if(e.localName==='rect'&&b.width>panel.viewBox.baseVal.width*.9)e.setAttribute('width',b.width+delta);else if(b.x>=left-8)translate(e,delta);}
       panel.setAttribute('width',Number(panel.getAttribute('width'))+delta);panel.setAttribute('viewBox',`0 0 ${panel.viewBox.baseVal.width+delta} ${panel.viewBox.baseVal.height}`);svg.setAttribute('viewBox',`0 0 ${svg.viewBox.baseVal.width+delta} ${svg.viewBox.baseVal.height}`);
      }
     }
     // The entry-name column must be measured in the actual font, not squeezed.
     const matrices=[...svg.querySelectorAll('svg')].filter(s=>[...s.children].some(t=>t.localName==='text'&&t.textContent==='Entry'));
     for(const matrix of matrices){
      const direct=[...matrix.children],labels=direct.filter(t=>t.localName==='text'&&Number(t.getAttribute('x'))===12&&t.textContent!=='Entry');
      const settings=direct.filter(t=>t.localName==='text'&&t.textContent==='Emmaloba');
      if(!labels.length||!settings.length)continue;
      const firstCentre=Math.min(...settings.map(t=>Number(t.getAttribute('x'))));
      const siteCentres=direct.filter(t=>t.localName==='text'&&['Emmaloba','Essunza'].includes(t.textContent)).map(t=>Number(t.getAttribute('x'))).sort((a,b)=>a-b);
      const pitch=siteCentres[1]-siteCentres[0],oldLeft=firstCentre-pitch/2;
      const needed=Math.max(...labels.map(t=>Number(t.getAttribute('x'))+t.getComputedTextLength()))+24;
      const delta=Math.max(0,needed-oldLeft);
      if(delta>0){
       for(const el of direct){
        if(!['text','rect','line','path','polygon','polyline','g','circle'].includes(el.localName))continue;
        const x=el.hasAttribute('x')?Number(el.getAttribute('x')):el.hasAttribute('cx')?Number(el.getAttribute('cx')):el.getBBox().x;
        if(x!==null&&x>=oldLeft-1)translate(el,delta);
       }
       const scale=Number(matrix.getAttribute('width'))/matrix.viewBox.baseVal.width;
       matrix.setAttribute('viewBox',`${matrix.viewBox.baseVal.x} ${matrix.viewBox.baseVal.y} ${matrix.viewBox.baseVal.width+delta} ${matrix.viewBox.baseVal.height}`);
       matrix.setAttribute('width',Number(matrix.getAttribute('width'))+delta*scale);
       let parent=matrix.parentElement;
       while(parent&&parent!==svg){
        if(parent.localName==='svg'){
         parent.setAttribute('width',Number(parent.getAttribute('width'))+delta*scale);
         const v=parent.viewBox.baseVal;parent.setAttribute('viewBox',`${v.x} ${v.y} ${v.width+delta*scale} ${v.height}`);
        }
        parent=parent.parentElement;
       }
       svg.setAttribute('viewBox',`0 0 ${svg.viewBox.baseVal.width+delta*scale} ${svg.viewBox.baseVal.height}`);
      }
     }
     // Wrap long panel headings and add real vertical space above their plots.
     for(const panel of [...svg.querySelectorAll('svg')]){
      const children=[...panel.children];
      if(children.some(t=>t.localName==='text'&&t.textContent==='Entry'))continue;
      const titles=children.filter(t=>t.localName==='text'&&parseInt(getComputedStyle(t).fontWeight)>=600&&!/^Season [123]$/.test(t.textContent));
      if(titles.length<2)continue;
      const rows=[...new Set(titles.map(t=>Number(t.getAttribute('y'))))].sort((a,b)=>a-b);
      const extra=new Map(rows.map(y=>[y,0]));
      for(const t of titles){
       const x=Number(t.getAttribute('x')),y=Number(t.getAttribute('y'));
       const peers=titles.filter(e=>Number(e.getAttribute('y'))===y).map(e=>Number(e.getAttribute('x'))).sort((a,b)=>a-b);
       if(peers.length<2)continue;
       const next=peers.find(v=>v>x+1),max=(next===undefined?panel.viewBox.baseVal.width:next)-x-18;
       if(t.getComputedTextLength()<=max)continue;
       const words=t.textContent.match(/\S+\s*/g)||[],lines=[];let line='';
       for(const word of words){t.textContent=line+word;if(line&&t.getComputedTextLength()>max){lines.push(line);line=word;}else line+=word;}
       if(line)lines.push(line);
       const step=parseFloat(getComputedStyle(t).fontSize)*1.17;
       t.textContent='';
       lines.forEach((s,i)=>{const span=document.createElementNS(svg.namespaceURI,'tspan');span.setAttribute('x',x);span.setAttribute('y',y+i*step);span.textContent=s;t.append(span);});
       extra.set(y,Math.max(extra.get(y),(lines.length-1)*step+3));
      }
      const total=[...extra.values()].reduce((a,b)=>a+b,0);
      if(total){
       for(const e of children){
        if(!e.getBBox||['title','desc','style','defs'].includes(e.localName))continue;
        if(e.localName==='rect'&&Number(e.getAttribute('width'))===panel.viewBox.baseVal.width&&Number(e.getAttribute('height'))===panel.viewBox.baseVal.height){e.setAttribute('height',panel.viewBox.baseVal.height+total);continue;}
        if(e.localName==='g'&&e.querySelector('text')?.textContent.includes('length (cm)')){translate(e,0,total/2);continue;}
        const y=e.localName==='text'?Number(e.getAttribute('y')):e.getBBox().y;
        const row=[...rows].reverse().find(v=>v<=y+1);if(row===undefined)continue;
        const before=rows.filter(v=>v<row).reduce((a,v)=>a+extra.get(v),0);
        const delta=before+(titles.includes(e)?0:extra.get(row));if(delta)translate(e,0,delta);
       }
       panel.setAttribute('height',Number(panel.getAttribute('height'))+total);
       panel.setAttribute('viewBox',`0 0 ${panel.viewBox.baseVal.width} ${panel.viewBox.baseVal.height+total}`);
       svg.setAttribute('viewBox',`0 0 ${svg.viewBox.baseVal.width} ${svg.viewBox.baseVal.height+total}`);
      }
     }
     // Nursery panels need a clear gap between one season's 100 and the next 0.
     for(const panel of [...svg.querySelectorAll('svg')]){
      const children=[...panel.children],titles=children.filter(t=>t.localName==='text'&&/^Season [123]$/.test(t.textContent));
      if(titles.length!==3||!children.some(t=>t.localName==='text'&&t.textContent.includes('Final recorded germination')))continue;
      const centres=titles.map(t=>Number(t.getAttribute('x'))).sort((a,b)=>a-b),edges=[(centres[0]+centres[1])/2,(centres[1]+centres[2])/2],gap=24;
      for(const e of children){
       if(!e.getBBox||['style','title','desc','defs'].includes(e.localName))continue;
       const b=e.getBBox();
       if(e.localName==='rect'&&b.width>panel.viewBox.baseVal.width*.9){e.setAttribute('width',b.width+2*gap);continue;}
       if(e.localName==='text'&&e.textContent.includes('Final recorded germination')){translate(e,gap);continue;}
       const centre=b.x+b.width/2,delta=centre>edges[1]?2*gap:centre>edges[0]?gap:0;
       if(delta)translate(e,delta);
      }
      panel.setAttribute('width',Number(panel.getAttribute('width'))+2*gap);panel.setAttribute('viewBox',`0 0 ${panel.viewBox.baseVal.width+2*gap} ${panel.viewBox.baseVal.height}`);
      svg.setAttribute('viewBox',`0 0 ${svg.viewBox.baseVal.width+2*gap} ${svg.viewBox.baseVal.height}`);
     }
     // Reflow the separately drawn top key as complete symbol-and-label items.
     const plot=[...svg.children].find(e=>e.localName==='g'&&/^translate\(0[ ,]+\d/.test(e.getAttribute('transform')||''));
     if(plot){
      const legend=[...svg.children].filter(e=>!['title','desc','style'].includes(e.localName)&&e!==plot&&!(e.localName==='g'&&e.querySelector('svg'))&&!(e.localName==='rect'&&!e.hasAttribute('x')&&e.getAttribute('fill')==='white'));
      const items=[];let item=[],hasText=false;
      for(const e of legend){
       if(e.localName!=='text'&&hasText){items.push(item);item=[];hasText=false;}
       item.push(e);if(e.localName==='text')hasText=true;
      }
      if(item.length)items.push(item);
      let x=12,y=0,rowHeight=0;
      for(const elements of items){
       const g=document.createElementNS(svg.namespaceURI,'g');svg.append(g);elements.forEach(e=>g.append(e));
       const b=g.getBBox(),gap=20;
       if(x+b.width>svg.viewBox.baseVal.width-12&&x>12){x=12;y+=rowHeight+14;rowHeight=0;}
       translate(g,x-b.x,y);x+=b.width+gap;rowHeight=Math.max(rowHeight,b.y+b.height);
      }
      const oldY=Number((plot.getAttribute('transform').match(/^translate\(0[ ,]+([-\d.]+)/)||[])[1]||0);
      const more=Math.max(0,y+rowHeight+18-oldY);
      if(more){translate(plot,0,more);svg.setAttribute('viewBox',`0 0 ${svg.viewBox.baseVal.width} ${svg.viewBox.baseVal.height+more}`);}
     }else{
      // Inline HTML legends contain adjacent text fragments in separate nodes.
      const top=[...svg.children].filter(e=>e.localName==='text'&&Number(e.getAttribute('y'))<30&&!e.hasAttribute('transform'));
      let end=-Infinity,baseline=null;
      for(const t of top){
       const b=t.getBBox();
       if(baseline===null||Math.abs(b.y-baseline)>5){end=-Infinity;baseline=b.y;}
       if(b.x<end+2)translate(t,end+2-b.x);
       const after=t.getBBox(),transform=t.transform.baseVal.consolidate();
       end=after.x+after.width+(transform?transform.matrix.e:0);
      }
     }
     // Separate lower-axis tick rows from intersecting left-axis ticks.
     for(let pass=0;pass<2;pass++)for(const panel of [svg,...svg.querySelectorAll('svg')]){
      const nums=[...panel.children].filter(e=>e.localName==='text'&&/^[-\d.\u2212]+$/.test(e.textContent.trim()));
      const shifts=new Map();
      for(let i=0;i<nums.length;i++)for(let j=i+1;j<nums.length;j++){
       const a=nums[i],b=nums[j],ab=a.getBoundingClientRect(),bb=b.getBoundingClientRect();
       const w=Math.min(ab.right,bb.right)-Math.max(ab.left,bb.left),h=Math.min(ab.bottom,bb.bottom)-Math.max(ab.top,bb.top);
       if(w>1&&h>1&&Math.abs(Number(a.getAttribute('y'))-Number(b.getAttribute('y')))>2){const lower=Number(a.getAttribute('y'))>Number(b.getAttribute('y'))?a:b,y=Number(lower.getAttribute('y'));shifts.set(y,Math.max(shifts.get(y)||0,(h+6)/Math.abs(lower.getScreenCTM().d)));}
       else if(w>1&&h>1&&pass===0){
        const y=Number(a.getAttribute('y')),row=nums.filter(n=>Math.abs(Number(n.getAttribute('y'))-y)<.1);
        if(row.length>=4)for(const tick of row){const x=Number(tick.getAttribute('x'));tick.setAttribute('text-anchor','end');tick.style.textAnchor='end';tick.setAttribute('transform',`rotate(-35 ${x} ${y}) `+(tick.getAttribute('transform')||''));}
       }
      }
      for(const t of nums){const delta=shifts.get(Number(t.getAttribute('y')));if(delta)translate(t,0,delta);}
     }
     // Horizontal axis descriptions sit below their tick labels.
     for(const label of svg.querySelectorAll('text')){
      if(!/Range \(days\)|Days after sowing|breadth.*\(cm\)|vine length.*\(cm\)/i.test(label.textContent))continue;
      if(/rotate|matrix/.test(label.getAttribute('transform')||''))continue;
      const m=label.getScreenCTM();if(Math.abs(m.d)<.001)continue;
      const b=label.getBoundingClientRect();let delta=0;
      for(const n of svg.querySelectorAll('text')){if(!/^[-\d.\u2212]+$/.test(n.textContent.trim()))continue;const a=n.getBoundingClientRect();if(a.right>b.left&&a.left<b.right&&a.top<b.bottom&&a.bottom>b.top&&a.top<b.top)delta=Math.max(delta,(a.bottom-b.top+5)/Math.abs(m.d));}
      if(delta)translate(label,0,delta);
     }
     // Extend the canvas for labels rather than clipping or distorting them.
     const bounds=[...svg.querySelectorAll('text')].map(t=>t.getBoundingClientRect());
     const box=svg.getBoundingClientRect(),unit=svg.viewBox.baseVal.width/box.width;
     const left=Math.min(0,...bounds.map(b=>(b.left-box.left)*unit))-3;
     const top=Math.min(0,...bounds.map(b=>(b.top-box.top)*unit))-3;
     const right=Math.max(svg.viewBox.baseVal.width,...bounds.map(b=>(b.right-box.left)*unit))+3;
     const bottom=Math.max(svg.viewBox.baseVal.height,...bounds.map(b=>(b.bottom-box.top)*unit))+3;
     svg.setAttribute('viewBox',`${number(left)} ${number(top)} ${number(right-left)} ${number(bottom-top)}`);
     svg.setAttribute('width',widthInches+'in');
     svg.setAttribute('height',(widthInches*(bottom-top)/(right-left))+'in');
    }
    const properties=['fill','fill-opacity','fill-rule','stroke','stroke-width','stroke-opacity','stroke-linecap','stroke-linejoin',
     'stroke-dasharray','stroke-dashoffset','opacity','clip-path','clip-rule','stop-color','stop-opacity','display','visibility',
     'font-family','font-size','font-weight','font-style','text-anchor','dominant-baseline','letter-spacing','word-spacing','overflow'];
    const elements=[svg,...svg.querySelectorAll('*')];
    const styles=elements.map(el=>Object.fromEntries(properties.map(p=>[p,getComputedStyle(el).getPropertyValue(p)])));
    const texts=elements.filter(el=>el.localName==='text');
    const prior=texts.map(t=>({text:t.textContent,bbox:t.getBBox()}));
    for(let i=0;i<elements.length;i++){
     const el=elements[i];
     if(el.localName==='style')continue;
     for(const [property,value] of Object.entries(styles[i])){
      if(!value||value==='normal'&&['letter-spacing','word-spacing'].includes(property))continue;
      const local=value.replace(/url\(["']?[^#)]*#([^"')]+)["']?\)/g,'url(#$1)');
      const officeValue=['stroke-dasharray','stroke-dashoffset'].includes(property)?local.replace(/px/g,'').replace(/,/g,' '):local;
      el.setAttribute(property,property==='font-size'?parseFloat(officeValue):officeValue);
     }
     el.removeAttribute('style');
    }
    svg.querySelectorAll('style').forEach(el=>el.remove());
    for(let i=0;i<texts.length;i++){
     const t=texts[i],old=prior[i];
     t.removeAttribute('textLength');t.removeAttribute('lengthAdjust');
     t.setAttribute('dominant-baseline','auto');
     const box=t.getBBox();
     const y=t.y.baseVal.numberOfItems?t.y.baseVal.getItem(0).value:0;
     const newY=y+old.bbox.y-box.y;
     t.setAttribute('y',newY);
     t.setAttribute('font-family','Arial');
     if(t.parentElement===svg&&t.getAttribute('transform')?.includes('rotate(-90')){
      const area=svg.getBoundingClientRect(),b=t.getBoundingClientRect();
      const scale=svg.viewBox.baseVal.height/area.height;
      let shift=0;
      if(b.bottom>area.bottom-2)shift=(area.bottom-2-b.bottom)*scale;
      else if(b.top<area.top+2)shift=(area.top+2-b.top)*scale;
      if(shift)t.setAttribute('transform',`translate(0 ${shift}) `+t.getAttribute('transform'));
     }
     if(t.textContent!==old.text)throw new Error('Text changed');
    }
    // Remove redundant attributes by inheritance, retaining the same computed style.
    const defaults={'opacity':'1','display':'inline','visibility':'visible','clip-path':'none','stroke-dashoffset':'0','stop-color':'rgb(0, 0, 0)','stop-opacity':'1'};
    const inherited=properties.filter(p=>!Object.keys(defaults).includes(p));
    for(const el of elements){
     if(el.localName==='style')continue;
     const parent=el.parentElement;
     for(const p of inherited){if(p==='font-family'&&el.localName==='text')continue;if(parent&&el.hasAttribute(p)&&el.getAttribute(p)===parent.getAttribute(p))el.removeAttribute(p);}
     for(const [p,value] of Object.entries(defaults)){if(el.getAttribute(p)===value)el.removeAttribute(p);}
    }
    if(natural){
     for(const label of svg.querySelectorAll('text')){
      if(!/Range \(days\)|Days after sowing|breadth.*\(cm\)|vine length.*\(cm\)/i.test(label.textContent))continue;
      const m=label.getScreenCTM();if(Math.abs(m.d)<.001)continue;
      const b=label.getBoundingClientRect();let delta=0;
      for(const n of svg.querySelectorAll('text')){if(!/^[-\d.\u2212]+$/.test(n.textContent.trim()))continue;const a=n.getBoundingClientRect();if(a.right>b.left&&a.left<b.right&&a.top<b.bottom&&a.bottom>b.top)delta=Math.max(delta,(a.bottom-b.top+7)/Math.abs(m.d));}
      if(delta)translate(label,0,delta);
     }
     // Word clips nested SVG viewports even where browsers honour overflow.
     // Expand their bounds and offset their placement by the same amount so
     // every painted coordinate and letter proportion remains unchanged.
     for(const nested of [...svg.querySelectorAll('svg')].reverse()){
      const v=nested.viewBox.baseVal,w=Number(nested.getAttribute('width')),h=Number(nested.getAttribute('height'));
      if(!v.width||!v.height||!w||!h)continue;
      const inverse=nested.getScreenCTM().inverse(),points=[];
      for(const t of nested.querySelectorAll('text')){const b=t.getBoundingClientRect();for(const [x,y] of [[b.left,b.top],[b.right,b.top],[b.left,b.bottom],[b.right,b.bottom]])points.push(new DOMPoint(x,y).matrixTransform(inverse));}
      if(!points.length)continue;
      const left=Math.min(v.x,...points.map(p=>p.x)),top=Math.min(v.y,...points.map(p=>p.y)),right=Math.max(v.x+v.width,...points.map(p=>p.x)),bottom=Math.max(v.y+v.height,...points.map(p=>p.y));
      if(left>=v.x-.1&&top>=v.y-.1&&right<=v.x+v.width+.1&&bottom<=v.y+v.height+.1)continue;
      const x=left-2,y=top-2,width=right-left+4,height=bottom-top+4,scale=Math.min(w/v.width,h/v.height);
      nested.setAttribute('x',Number(nested.getAttribute('x')||0)+(x-v.x)*scale);nested.setAttribute('y',Number(nested.getAttribute('y')||0)+(y-v.y)*scale);
      nested.setAttribute('width',w+(width-v.width)*scale);nested.setAttribute('height',h+(height-v.height)*scale);nested.setAttribute('viewBox',`${x} ${y} ${width} ${height}`);
     }
     const v=svg.viewBox.baseVal,box=svg.getBoundingClientRect(),scale=v.width/box.width,bounds=[...svg.querySelectorAll('text')].map(t=>t.getBoundingClientRect());
     const x=Math.min(v.x,...bounds.map(b=>v.x+(b.left-box.left)*scale))-3,y=Math.min(v.y,...bounds.map(b=>v.y+(b.top-box.top)*scale))-3;
     const right=Math.max(v.x+v.width,...bounds.map(b=>v.x+(b.right-box.left)*scale))+3,bottom=Math.max(v.y+v.height,...bounds.map(b=>v.y+(b.bottom-box.top)*scale))+3;
     svg.setAttribute('viewBox',`${number(x)} ${number(y)} ${number(right-x)} ${number(bottom-y)}`);svg.setAttribute('height',(widthInches*(bottom-y)/(right-x))+'in');svg.setAttribute('data-typography','natural-arial-1');
    }
    return new XMLSerializer().serializeToString(svg);
   },{natural:job.natural,widthInches:job.widthInches});
   fs.writeFileSync(job.destination,result);
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
'''
    geometry=('x','y','width','height','cx','cy','r','rx','ry','x1','y1','x2','y2','points','d','transform')
    shapes={'rect','ellipse','circle','path','polyline','polygon','line','g'}
    def marks(root):
        return [(etree.QName(el).localname,tuple((key,el.get(key)) for key in geometry if el.get(key) is not None))
                for el in root.iter() if isinstance(el.tag,str) and etree.QName(el).localname in shapes]
    compatible={}
    with TemporaryDirectory(dir=OUT) as directory:
        directory=Path(directory)
        jobs=[dict(source=str((figure_folder/row['SVG']).resolve()),destination=str(directory/row['SVG']),natural=natural,
                   widthInches=float(etree.parse(str(figure_folder/row['SVG'])).getroot().get('width').removesuffix('in'))) for row in index]
        manifest=directory/'jobs.json'
        manifest.write_text(json.dumps(jobs),encoding='utf-8')
        subprocess.run([str(node),'-e',runner,str(Path(sharp).parent/'playwright'),str(manifest)],check=True)
        for row in index:
            original=etree.fromstring((figure_folder/row['SVG']).read_bytes())
            blob=(directory/row['SVG']).read_bytes()
            revised=etree.fromstring(blob)
            if not natural:
                assert marks(original)==marks(revised),row['Figure']
                assert original.get('viewBox')==revised.get('viewBox')
            texts=lambda root:[''.join(t.itertext()) for t in root.xpath('//*[local-name()="text"]')]
            if natural:
                before,after=Counter(texts(original)),Counter(texts(revised))
                assert set(before)==set(after) and all(after[t]<=before[t] for t in after),row['Figure']
                assert all(before[t]>1 and after[t]>=1 for t in before if before[t]!=after[t]),row['Figure']
            else:
                assert texts(original)==texts(revised),row['Figure']
            assert not revised.xpath('//*[local-name()="image" or local-name()="foreignObject"]')
            compatible[row['SVG']]=blob
    return compatible


def refresh_typography(report,figure_folder,node,sharp):
    """Re-export the existing native artwork with natural Arial and measured layout."""
    from lxml import etree
    original=read_report(report)
    figures=report_figures(original)
    with (figure_folder/'figure-index.csv').open(encoding='utf-8-sig',newline='') as stream:
        index=list(csv.DictReader(stream))
    assert len(index)==len(figures)==265
    for figure,row in zip(figures,index,strict=True):
        assert row['Figure']==f'Figure {figure["number"]}' and row['Title']==figure['title']
        assert row['Source image SHA-256']==sha256(figure['blob']).hexdigest()
        for kind in ('SVG','PNG'):
            assert sha256((figure_folder/row[kind]).read_bytes()).hexdigest()==row[kind+' SHA-256']
    output=OUT/'figures'
    assert output.resolve()!=figure_folder.resolve(),'Keep the installed collection intact until review.'
    output.mkdir(exist_ok=True)
    natural=word_compatible_svgs(index,figure_folder,node,sharp,natural=True)
    jobs=[]
    for row in index:
        svg=output/row['SVG'];svg.write_bytes(natural[row['SVG']])
        root=etree.fromstring(natural[row['SVG']]);view=list(map(float,root.get('viewBox').split()))
        width_inches=float(root.get('width').removesuffix('in'))
        width,height=round(width_inches*600),round(width_inches*600*view[3]/view[2])
        row['PNG width (px)'],row['PNG height (px)']=width,height
        row['Source Word SHA-256']=sha256(original).hexdigest()
        if sha256(natural[row['SVG']]).hexdigest()==row['SVG SHA-256'] and width==int(row['PNG width (px)']) and height==int(row['PNG height (px)']):
            from shutil import copyfile
            copyfile(figure_folder/row['PNG'],output/row['PNG'])
        else:
            jobs.append(dict(svg=str(svg.resolve()),png=str((output/row['PNG']).resolve()),width=width,height=height))
    render_pngs(output,jobs,node,sharp)
    verify_figure_files(output,index)
    for row in index:
        for kind in ('SVG','PNG'):row[kind+' SHA-256']=sha256((output/row[kind]).read_bytes()).hexdigest()
    with (output/'figure-index.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(index[0]));writer.writeheader();writer.writerows(index)
    assert read_report(report)==original
    print('Regenerated 265 figure pairs with natural Arial typography into',output,flush=True)


def write_lossless_word_archive(package,destination,changed,removed=(),additions=None):
    """Shared lossless archive writer for initial and revised Word exports."""
    additions=additions or {}
    with ZipFile(destination,'w',compression=ZIP_DEFLATED,compresslevel=9) as saved:
        for info in package.infolist():
            if info.filename not in removed:
                saved.writestr(deepcopy(info),changed.get(info.filename,package.read(info.filename)),compress_type=ZIP_DEFLATED,compresslevel=9)
        for name,data in additions.items():saved.writestr(name,data,compress_type=ZIP_DEFLATED,compresslevel=9)
    with ZipFile(destination) as saved:
        assert all(i.compress_type==ZIP_DEFLATED for i in saved.infolist())
        for name in package.namelist():
            if name not in removed:assert saved.read(name)==changed.get(name,package.read(name)),name
        for name,data in additions.items():assert saved.read(name)==data,name


def save_svg_only_package(payload,doc,destination,retired_figure_ids=()):
    """Apply the accepted SVG-only, losslessly compressed Word packaging.

    Reuse this for scoped Word revisions as well as initial image insertion.
    Raster logos are retained. Unreferenced numbered-figure fallbacks and
    explicitly retired vectors are removed; unrelated parts retain their bytes.
    """
    from copy import deepcopy
    from lxml import etree
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    svg_ns='http://schemas.microsoft.com/office/drawing/2016/SVG/main'
    candidates=set();fallback_ids=set();count=0
    for p in doc.paragraphs:
        if p.style.name!='Caption' or not p.text.startswith('Figure '):continue
        image=p._p.getprevious();blip=image.xpath('.//a:blip')[0]
        variants=blip.findall('.//{'+svg_ns+'}svgBlip')
        rid=(variants[0] if variants else blip).get(qn('r:embed'))
        assert str(doc.part.related_parts[rid].partname).endswith('.svg')
        prior=blip.get(qn('r:embed'))
        if prior and prior!=rid:
            part=doc.part.related_parts[prior]
            assert str(part.partname).endswith('.png')
            candidates.add(str(part.partname).lstrip('/'));fallback_ids.add(prior)
        blip.attrib.pop(qn('r:embed'),None)
        if not variants:
            extlist=blip.find(qn('a:extLst'))
            if extlist is None:extlist=OxmlElement('a:extLst');blip.append(extlist)
            extension=OxmlElement('a:ext');extension.set('uri','{96DAC541-7B7A-43D3-8B79-37D633B846F1}');extlist.append(extension)
            variant=etree.SubElement(extension,'{'+svg_ns+'}svgBlip');variant.set(qn('r:embed'),rid)
        count+=1
    used=set(doc.element.xpath('//@r:embed|//@r:link'))
    # Explicitly retired numbered vectors may be removed after consolidation.
    # Shared media are retained if another relationship still reaches them.
    for rid in retired_figure_ids:
        assert rid not in used,'A retired figure is still referenced.'
        rel=doc.part.rels[rid]
        assert rel.reltype.endswith('/image') and str(rel.target_part.partname).endswith('.svg')
        candidates.add(str(rel.target_part.partname).lstrip('/'));doc.part.drop_rel(rid)
    for rid,rel in list(doc.part.rels.items()):
        if rid not in used and rel.reltype.endswith('/image') and str(rel.target_part.partname).endswith('.png'):
            candidates.add(str(rel.target_part.partname).lstrip('/'));fallback_ids.add(rid)
    for rid in fallback_ids-used:doc.part.drop_rel(rid)
    parts={str(p.partname).lstrip('/'):p.blob for p in doc.part.package.parts}
    removed=candidates-set(parts)
    settings=doc.settings.element
    if settings.find(qn('w:doNotAutoCompressPictures')) is None:settings.append(OxmlElement('w:doNotAutoCompressPictures'))
    changed={'word/document.xml':etree.tostring(doc.element,xml_declaration=True,encoding='UTF-8',standalone=True),
             'word/_rels/document.xml.rels':doc.part.rels.xml,
             'word/settings.xml':etree.tostring(settings,xml_declaration=True,encoding='UTF-8',standalone=True)}
    with ZipFile(BytesIO(payload)) as old:
        types=etree.fromstring(old.read('[Content_Types].xml'))
        for el in list(types):
            if el.get('PartName','').lstrip('/') in removed:types.remove(el)
        changed['[Content_Types].xml']=etree.tostring(types,xml_declaration=True,encoding='UTF-8',standalone=True)
        additions={}
        # Preserve an approved reference comment added during a scoped revision.
        # Existing comment nodes and unrelated package parts retain their bytes.
        if 'word/comments.xml' in parts and 'word/comments.xml' in old.namelist():
            if parts['word/comments.xml']!=old.read('word/comments.xml'):
                changed['word/comments.xml']=parts['word/comments.xml']
        for name,data in parts.items():
            if not name.startswith('word/media/'):continue
            if name not in old.namelist():additions[name]=data
            elif old.read(name)!=data:changed[name]=data
        # A newly approved figure may introduce a new SVG relationship. The
        # existing SVG content-type default covers it; retain unrelated types.
        if additions:
            assert all(name.endswith('.svg') for name in additions)
            assert any(x.get('Extension')=='svg' and x.get('ContentType')=='image/svg+xml' for x in types)
        write_lossless_word_archive(old,destination,changed,removed,additions)
    # Inspect the saved package, not just the document object used to write it.
    reopened=Document(destination)
    for p in reopened.paragraphs:
        if p.style.name=='Caption' and p.text.startswith('Figure '):
            blip=p._p.getprevious().xpath('.//a:blip')[0]
            assert blip.get(qn('r:embed')) is None,'A numbered figure retained a raster fallback.'
            variants=blip.findall('.//{'+svg_ns+'}svgBlip');assert len(variants)==1
            image=reopened.part.related_parts[variants[0].get(qn('r:embed'))]
            root=etree.fromstring(image.blob)
            assert not root.xpath('//*[local-name()="image" or local-name()="foreignObject"]')
    return {'svg_figures':count,'removed_figure_fallbacks':sorted(removed),'changed_parts':sorted(changed)}


def word_svg_copy(report,destination,figure_folder,node,sharp,svg_only=False):
    """Replace numbered pictures in a separate Word package, preserving other content."""
    from lxml import etree
    from docx.oxml.ns import qn

    assert report.resolve()!=destination.resolve(),'The original report must be preserved.'
    assert not destination.exists(),'The comparison destination is already occupied.'
    original=read_report(report)
    figures=report_figures(original)
    with (figure_folder/'figure-index.csv').open(encoding='utf-8-sig',newline='') as stream:
        index=list(csv.DictReader(stream))
    assert len(index)==len(figures)==265
    for figure,row in zip(figures,index,strict=True):
        assert row['Figure']==f'Figure {figure["number"]}' and row['Title']==figure['title']
        assert row['Source image SHA-256']==sha256(figure['blob']).hexdigest(),row['Figure']
        for kind in ('SVG','PNG'):
            assert sha256((figure_folder/row[kind]).read_bytes()).hexdigest()==row[kind+' SHA-256'],row[kind]
    # Reviewed masters already use explicit Office-compatible attributes.
    compatible={row['SVG']:(figure_folder/row['SVG']).read_bytes() for row in index}
    for row in index:
        root=etree.fromstring(compatible[row['SVG']])
        assert not root.xpath('//@textLength|//@lengthAdjust'),'Regenerate natural typography before Word insertion.'

    svg_ns='http://schemas.microsoft.com/office/drawing/2016/SVG/main'
    relationship_ns='http://schemas.openxmlformats.org/package/2006/relationships'
    content_ns='http://schemas.openxmlformats.org/package/2006/content-types'
    image_type='http://schemas.openxmlformats.org/officeDocument/2006/relationships/image'
    svg_extension='{96DAC541-7B7A-43D3-8B79-37D633B846F1}'
    with ZipFile(BytesIO(original)) as package:
        assert not any(name.startswith('_xmlsignatures/') for name in package.namelist())
        document=etree.fromstring(package.read('word/document.xml'))
        source_document=deepcopy(document)
        relationships=etree.fromstring(package.read('word/_rels/document.xml.rels'))
        content_types=etree.fromstring(package.read('[Content_Types].xml'))
        body=document.find(qn('w:body'))
        old_ids=set()
        additions={}
        payloads={}
        existing_ids={r.get('Id') for r in relationships}
        replaced=[]
        resized=[]
        for picture,caption in zip(body,list(body)[1:]):
            match=re.match(r'^Figure (\d+)  ',''.join(caption.itertext(tag=qn('w:t'))))
            blips=picture.findall('.//'+qn('a:blip'))
            if not match or not blips:
                continue
            number=int(match[1])
            row=index[number-1]
            assert len(blips)==1
            blip=blips[0]
            root=etree.fromstring(compatible[row['SVG']])
            view=list(map(float,root.get('viewBox').split()))
            extent=picture.find('.//'+qn('wp:extent'))
            height=str(round(int(extent.get('cx'))*view[3]/view[2]))
            if extent.get('cy')!=height:
                resized.append((number,extent.get('cy'),height))
            extent.set('cy',height)
            for inner in picture.findall('.//'+qn('a:xfrm')+'/'+qn('a:ext')):
                inner.set('cy',height)
            old_ids.add(blip.get(qn('r:embed')))
            ids={kind:f'rIdTlv{kind.title()}{number:03d}' for kind in ('PNG','SVG')}
            assert not set(ids.values()).intersection(existing_ids)
            existing_ids.update(ids.values())
            for kind in (('SVG',) if svg_only else ('PNG','SVG')):
                part=f'word/media/tlv-figure-{number:03d}.{kind.lower()}'
                data=compatible[row[kind]] if kind=='SVG' else (figure_folder/row[kind]).read_bytes()
                fingerprint=(kind,sha256(data).digest())
                if fingerprint in payloads:
                    part=payloads[fingerprint]
                else:
                    assert part not in package.namelist()
                    additions[part]=data
                    payloads[fingerprint]=part
                etree.SubElement(relationships,'{'+relationship_ns+'}Relationship',
                                 Id=ids[kind],Type=image_type,Target=part.removeprefix('word/'))
            if svg_only:
                blip.attrib.pop(qn('r:embed'),None)
            else:
                blip.set(qn('r:embed'),ids['PNG'])
            extensions=blip.find(qn('a:extLst'))
            if extensions is None:
                extensions=etree.SubElement(blip,qn('a:extLst'))
            for existing in list(extensions):
                if existing.get('uri')==svg_extension:
                    extensions.remove(existing)
            extension=etree.SubElement(extensions,qn('a:ext'),uri=svg_extension)
            svg=etree.SubElement(extension,'{'+svg_ns+'}svgBlip',nsmap={'asvg':svg_ns})
            svg.set(qn('r:embed'),ids['SVG'])
            replaced.append(number)
        assert replaced==list(range(1,266))

        used=set(document.xpath('//@r:embed|//@r:link',namespaces={'r':qn('r:embed').split('}')[0][1:]}))
        removed_parts=set()
        for relationship in list(relationships):
            if relationship.get('Id') in old_ids-used:
                assert relationship.get('Type')==image_type
                removed_parts.add(posixpath.normpath(posixpath.join('word',relationship.get('Target'))))
                relationships.remove(relationship)
        # A media part may also be referenced from a header or another drawing.
        remaining_relationships=[('word/_rels/document.xml.rels',relationships)]
        for name in package.namelist():
            if name.endswith('.rels') and name!='word/_rels/document.xml.rels':
                remaining_relationships.append((name,etree.fromstring(package.read(name))))
        for name,root in remaining_relationships:
            base=posixpath.dirname(posixpath.dirname(name))
            for relationship in root:
                if relationship.get('TargetMode')=='External':
                    continue
                target=relationship.get('Target','')
                absolute=target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join(base,target))
                removed_parts.discard(absolute)
        for override in list(content_types):
            if override.get('PartName','').lstrip('/') in removed_parts:
                content_types.remove(override)
        if not any(c.get('Extension')=='svg' for c in content_types):
            etree.SubElement(content_types,'{'+content_ns+'}Default',Extension='svg',ContentType='image/svg+xml')
        changed={
            'word/document.xml':etree.tostring(document,encoding='UTF-8',xml_declaration=True,standalone=True),
            'word/_rels/document.xml.rels':etree.tostring(relationships,encoding='UTF-8',xml_declaration=True,standalone=True),
            '[Content_Types].xml':etree.tostring(content_types,encoding='UTF-8',xml_declaration=True,standalone=True),
        }
        settings=etree.fromstring(package.read('word/settings.xml'))
        if settings.find(qn('w:doNotAutoCompressPictures')) is None:
            etree.SubElement(settings,qn('w:doNotAutoCompressPictures'))
        changed['word/settings.xml']=etree.tostring(settings,encoding='UTF-8',xml_declaration=True,standalone=True)
        destination.parent.mkdir(parents=True,exist_ok=True)
        with TemporaryDirectory(dir=OUT) as directory:
            candidate=Path(directory)/destination.name
            write_lossless_word_archive(package,candidate,changed,removed_parts,additions)
            with ZipFile(candidate) as saved:
                for name in package.namelist():
                    if name not in removed_parts and name not in changed:
                        assert saved.read(name)==package.read(name),name
                restored=etree.fromstring(saved.read('word/document.xml'))
                for before,after in zip(source_document.findall('.//'+qn('wp:extent')),restored.findall('.//'+qn('wp:extent')),strict=True):
                    after.set('cy',before.get('cy'))
                for before,after in zip(source_document.findall('.//'+qn('a:xfrm')+'/'+qn('a:ext')),restored.findall('.//'+qn('a:xfrm')+'/'+qn('a:ext')),strict=True):
                    after.set('cy',before.get('cy'))
                svg_nodes=restored.findall('.//{'+svg_ns+'}svgBlip')
                assert len(svg_nodes)==265
                # Restore just the image references to prove all other XML is preserved.
                for before,after in zip(source_document.findall('.//'+qn('a:blip')),restored.findall('.//'+qn('a:blip')),strict=True):
                    if before.get(qn('r:embed')) not in old_ids:
                        continue
                    after.set(qn('r:embed'),before.get(qn('r:embed')))
                    extensions=after.find(qn('a:extLst'))
                    for extension in list(extensions):
                        if extension.get('uri')==svg_extension:
                            extensions.remove(extension)
                    if before.find(qn('a:extLst')) is None and not len(extensions):
                        after.remove(extensions)
                assert etree.tostring(source_document,method='c14n')==etree.tostring(restored,method='c14n')
            assert read_report(report)==original,'The source report changed during assembly.'
            candidate.replace(destination)
    print('Created comparison copy with 265 embedded SVGs'+(' and no duplicate PNG fallbacks.' if svg_only else ' and matching 600 dpi PNG fallbacks.'),flush=True)
    print('Source Word SHA-256',sha256(original).hexdigest(),flush=True)
    print('Comparison Word SHA-256',sha256(destination.read_bytes()).hexdigest(),flush=True)


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    for option in ('node','sharp'):
        parser.add_argument(f'--{option}',type=Path)
    parser.add_argument('--report',type=Path,required=True,help='Explicit source report for this historical figure-export workflow; use the matching figure index for the selected edition.')
    parser.add_argument('--reuse-native',action='store_true',help='Reuse verified native drawing records from this build directory')
    parser.add_argument('--refresh-typography',action='store_true',help='Regenerate indexed native figures with natural Arial typography')
    parser.add_argument('--word-copy',type=Path,help='Create a separate Word copy with the indexed SVGs embedded')
    parser.add_argument('--svg-only',action='store_true',help='Embed native SVGs without raster fallbacks; retain separate 600 dpi PNGs')
    parser.add_argument('--figure-folder',type=Path,default=Path('outputs/catalogue/figures'))
    args=parser.parse_args()
    if args.refresh_typography:
        if not (args.node and args.sharp):parser.error('Typography regeneration requires --node and --sharp.')
        refresh_typography(args.report,args.figure_folder,args.node,args.sharp)
    elif args.word_copy:
        word_svg_copy(args.report,args.word_copy,args.figure_folder,args.node,args.sharp,args.svg_only)
    else:
        if not (args.node and args.sharp):
            parser.error('Figure rendering requires --node and --sharp.')
        all_figures(args.report,args.node,args.sharp,args.reuse_native)

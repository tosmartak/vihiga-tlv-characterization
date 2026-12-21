"""Verify the deployable static package without local datasets or Office files."""
import argparse
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
import xml.etree.ElementTree as ET

PDF_NAME = 'vihiga-tlv-catalogue-supplement-revised-print.pdf'
PDF_SHA = '550dc146ba60dff4cf12ca1dce9e79eb6a55c89ffc5fe024c21b4f446efc2214'


def verify_package(folder):
    folder = Path(folder).resolve()
    manifest = json.loads((folder/'release-manifest.json').read_text(encoding='utf-8'))
    payload = (folder/'data.js').read_bytes()
    data = json.loads(payload.decode('utf-8').removeprefix('window.TLV=').strip().removesuffix(';'))
    assert manifest['dataset_version'] == data['freeze'] == '1.0.0'
    assert manifest['data_sha256'] == sha256(payload).hexdigest()
    assert manifest['report_sha256'] == data['report_sha256'] == '5d0159f919e935320525f5d165b649902417e5571dad02acabcc30baa78e6dea'
    assert len(data['crops']) == 8 and len(data['figures']) == manifest['figures'] == 181
    assert {k for k in data['tables'] if k.startswith('S')} == {f'S{i}' for i in range(1,96)}
    assert len(manifest['table_links']) == len(data['tables']) == 167
    expected = {'index.html','app.js','app.css','data.js','release-manifest.json','assets/alliance-cgiar.jpg','assets/biovision.jpg','assets/favicon.svg','assets/favicon.ico','downloads/'+PDF_NAME}
    for figure in data['figures']:
        for kind in ['svg','png']:
            name = figure[kind]
            assert name.startswith('../figures/crop-comparisons/')
            name = name[3:]
            assert '..' not in PurePosixPath(name).parts and not PurePosixPath(name).is_absolute()
            expected.add(name)
    actual = {p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file()}
    assert actual == expected, f'Unexpected or missing public assets: {actual ^ expected}'
    assert not any(p.is_symlink() for p in folder.rglob('*')), 'No links into local research files.'
    assert {r['path'] for r in manifest['assets']} == expected-{'release-manifest.json'}
    for record in manifest['assets']:
        path = folder/record['path']
        assert path.stat().st_size == record['bytes'] and sha256(path.read_bytes()).hexdigest() == record['sha256'], str(path)
    assert sha256((folder/'downloads'/PDF_NAME).read_bytes()).hexdigest() == PDF_SHA
    markup = (folder/'index.html').read_text(encoding='utf-8')
    assert 'data-release="public"' in markup and 'src="data.js"' in markup and 'src="app.js"' in markup
    assert 'interactive preview requires' not in markup
    js = (folder/'app.js').read_text(encoding='utf-8')
    assert '<link rel="icon" href="assets/favicon.ico" sizes="16x16 32x32 48x48">' in markup
    assert '<link rel="icon" type="image/svg+xml" href="assets/favicon.svg">' in markup
    svg=ET.fromstring((folder/'assets/favicon.svg').read_bytes())
    assert svg.attrib['viewBox']=='0 0 24 24'
    assert svg.find('{http://www.w3.org/2000/svg}path').attrib['d']==re.search(r"const icons=\{leaf:'([^']+)'",js)[1]
    assert svg.attrib['stroke']==re.search(r'--green:(#[0-9a-fA-F]{6})',(folder/'app.css').read_text())[1]
    assert not svg.findall('.//{http://www.w3.org/2000/svg}script')
    ico=(folder/'assets/favicon.ico').read_bytes()
    assert ico[:6]==b'\x00\x00\x01\x00\x03\x00'
    assert {(ico[6+16*i],ico[7+16*i])for i in range(3)}=={(16,16),(32,32),(48,48)}
    assert 'downloads/'+PDF_NAME in js and 'figureURL(f.svg)' in js and 'figureURL(f.png)' in js
    assert not re.search(r'href=[\"\'][^\"\']*\.docx',js)
    assert "get('table')" in js and "set('table',k)" in js and 'Copy link to this table' in js
    assert "closeDrawer(false);filtersOpen=false;parseHash();render();" in js
    assert all(link == '#view=tables&table='+key for key,link in manifest['table_links'].items())
    return dict(public_assets=len(actual),bytes=sum((folder/p).stat().st_size for p in actual),figures=181,figure_pairs=181,supplementary_pdf_sha256=PDF_SHA,supplementary_table_links=95,all_table_links=167,unexpected_files=0)


def negative_checks(folder):
    """Reject extra research files and missing or changed publication assets."""
    tiny = Path(folder)/'absent-package'
    assert not tiny.exists()
    try:
        verify_package(tiny)
    except (AssertionError,FileNotFoundError):
        pass
    else:
        raise AssertionError('A missing package was accepted.')
    marker = Path(folder)/'unapproved-dataset.xlsx'
    assert not marker.exists()
    marker.write_bytes(b'negative-test-only')
    try:
        try:
            verify_package(folder)
        except AssertionError as error:
            assert 'Unexpected or missing public assets' in str(error)
        else:
            raise AssertionError('An unapproved file was accepted.')
    finally:
        marker.unlink()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--site',type=Path,required=True)
    parser.add_argument('--negative-checks',action='store_true')
    args = parser.parse_args()
    result = verify_package(args.site)
    if args.negative_checks:
        negative_checks(args.site)
        result['negative_checks'] = 2
    print(json.dumps(result))

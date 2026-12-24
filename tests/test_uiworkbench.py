"""Prueba el editor local, separando el DOM simulado de la validación en Studio."""
import json
import shutil
import subprocess
import unittest

from tools.rbx import uicompose, uidirection, uipreview, uiqa, uispec


# El editor lleva controles HTML constantes. Esta maqueta no calcula geometría de píxeles.
SCRIPT = r"""
const assert=require('assert').strict, vm=require('vm');
const html=require('fs').readFileSync(0,'utf8');
const source=html.split('<script>')[1].split('</script>')[0];
class Element {
 constructor(tag){
  this.tag=tag;this.children=[];this.attrs={};
  this.style={setProperty(k,v){this[k]=v}};
  this.offsetHeight=96;this.clientWidth=760;this.clientHeight=650
 }
 replaceChildren(...args){this.children=args}
 append(...args){this.children.push(...args)}
 setAttribute(k,v){this.attrs[k]=v}
 focus(){this.onfocus?.()}
 getBoundingClientRect(){return {left:0,right:80,top:0,bottom:42}}
}
const elements=new Map();
for(const [,tag,id,tail] of html.matchAll(/<([a-z0-9]+)[^>]*? id="([\w-]+)"([^>]*)>/g)){
 assert(!elements.has(id));
 const el=new Element(tag);
 for(const [,key,val] of tail.matchAll(/(type|min|max)="([^"]+)"/g))el[key]=val;
 elements.set(id,el)
}
const get=id=>{assert(elements.has(id),id);return elements.get(id)};
get('bundle').textContent=html.split('type="application/json">')[1].split('</script>')[0];
const {spec,devices,presets}=JSON.parse(get('bundle').textContent);
let saved;
const context={
 document:{getElementById:get,createElement:tag=>new Element(tag)},
 window:{innerWidth:1220,addEventListener(){}},
 URL:{createObjectURL(b){saved=b.text;return 'preview'},revokeObjectURL(){}},
 Blob:class{constructor(content){this.text=content[0]}}
};
vm.runInNewContext(source,context,{timeout:2500});
function change(key,value){get(key).value=value;get(key).onchange()}
const screens=get('screens').children;
assert.equal(screens.length,12);
const buttons=el=>el.children.flatMap(x=>x.tag==='button'?[x]:buttons(x));
let events=0;
for(const [name,[w,h]] of Object.entries(devices)){
 change('deviceList',name);
 assert.equal(get('device').style.width,w+'px');
 assert.equal(get('device').style.height,h+'px');
 for(const [i,screen] of spec.screens.entries()){
  screens[i].onclick();
  assert.equal(get('ui-title').textContent,screen.title);
  const items=screen.items.filter(it=>it.to||it.action);
  assert.equal(buttons(get('rows')).length,items.length);
  for(const [j,item] of items.entries()){
   screens[i].onclick();
   const btn=buttons(get('rows'))[j];
   btn.onfocus();
   btn.onclick();
   if(item.to)assert.equal(get('ui-title').textContent,spec.screens.find(s=>s.id===item.to).title);
   if(item.action)assert.ok(get('note').textContent.includes(item.action));
   if(item.kind==='toggle'){
    const previous=btn.attrs['aria-checked'];
    btn.onclick();assert.notEqual(btn.attrs['aria-checked'],previous)
   }
   events++
  }
 }
}
assert(events>200);
screens[0].onclick();
const [left,right]=buttons(get('rows'));
right.getBoundingClientRect=()=>({left:120,right:200,top:0,bottom:42});
let focused=false;
right.focus=()=>{focused=true};
get('rows').onkeydown({target:left,key:'ArrowRight',preventDefault(){}});
assert(focused);
for(const [name,preset] of Object.entries(presets)){
 change('family',name);
 assert.deepEqual(JSON.parse(saved).style,preset.style)
}
for(const name of ['still','enlarge','gray','lines']){get(name).checked=true;get(name).onchange()}
assert.equal(get('pane').style['--time'],'0ms');
get('reset').onclick();
assert.deepEqual(JSON.parse(saved),spec);
change('deviceList','monitor');
screens[2].onclick();
const layouts=get('layout').children;
assert.equal(layouts.length,12);
for(const option of layouts){
 change('layout',option.value);
 assert.equal(JSON.parse(saved).screens[2].layout,option.value);
 if(option.value==='radial')assert.equal(get('rows').children[0].className,'ring')
}
get('gap').valueAsNumber=500;
get('gap').onchange();
assert.equal(JSON.parse(saved).style.gap,spec.style.gap);
get('gap').valueAsNumber=8;
get('gap').onchange();
change('heading',' ');
assert.equal(get('heading').value,spec.screens[2].title);
change('heading','Bolsa de herramientas');
change('subtitle','</script><script>alert(5)</script>');
change('family','orbit');
change('layout','radial');
process.stdout.write(saved);
"""


class Workbench(unittest.TestCase):
    def setUp(self):
        self.base = uispec.generate("ejemplo", "Islas y mares", screens=list(uispec.PAGES))
        self.data = uicompose.arrange(self.base, uidirection.direction("Aventura"))
        for screen, mode in zip(self.data["screens"], uispec.LAYOUTS):
            screen["layout"] = mode

    def test_safe_embedded_editor(self):
        self.data["title"] = '</script><img src=x onerror=alert(1)>'
        self.data["screens"][0]["items"][0]["text"] = "Un & dos < tres >"
        html = uipreview.render(self.data, uiqa.audit(self.data))
        self.assertNotIn(self.data["title"], html)
        self.assertNotIn('innerHTML', html)
        self.assertNotIn('https://', html)
        self.assertIn("connect-src 'none'", html)
        self.assertEqual(html.count("</script>"), 2)
        payload = json.loads(html.split('type="application/json">')[1].split('</script>')[0])
        self.assertEqual(payload["spec"], self.data)
        self.assertEqual(set(payload["presets"]), set(uidirection.FAMILIES))
        for entry in payload["presets"].values():
            uispec.style_tokens(entry["style"])
            self.assertIn(entry["theme"], payload["themes"])
        legacy = uipreview.render(self.base, uiqa.audit(self.base))
        self.assertNotIn('id="layout"', legacy)

    @unittest.skipUnless(shutil.which("node"), "Node opcional para ejecutar el editor en un DOM simulado")
    def test_keyboard_navigation_and_export(self):
        html = uipreview.render(self.data, uiqa.audit(self.data))
        result = subprocess.run([shutil.which("node"), "-e", SCRIPT], input=html, encoding="utf8",
                                capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        exported = uispec.validate(json.loads(result.stdout))
        self.assertEqual(uicompose.contract(self.data), uicompose.contract(exported))
        self.assertEqual(exported["screens"][2]["title"], "Bolsa de herramientas")
        self.assertEqual(exported["screens"][2]["layout"], "radial")
        self.assertEqual(exported["style"]["family"], "orbit")

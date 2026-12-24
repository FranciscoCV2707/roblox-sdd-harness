/* Prueba opcional sin navegador ni servicios. Ejecutar con node tests/lab_editor.cjs. */
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const crypto = require("node:crypto");
const template=fs.readFileSync(path.join(__dirname,"../tools/rbx/lab-editor.html"),"utf8").replace(/\r\n/g,"\n");
assert.equal(template.split("__EDITOR_DATA__").length,2);
const code=template.split("<script>")[1].split("</script>")[0];
assert.ok(template.includes("sha256-"+crypto.createHash("sha256").update(code).digest("base64")));
assert.ok(!code.includes("innerHTML"));
const context = new Proxy({}, {get:(o,k)=>o[k]||(()=>{})});
const fixture = {schema:1,width:96,depth:100,start:{x:0,z:30},
  targets:[{index:1,x:0,z:10},{index:2,x:-20,z:-10},{index:3,x:24,z:-15}],props:[]};

async function run(width,height,custom) {
  const all={}, listeners={};
  let blob, name;
  const element = id => ({
    id, value:"", checked:false, disabled:false, style:{}, classList:{toggle(){},remove(){}},
    addEventListener(k,fn){this["on"+k]=fn;}, replaceChildren(){}, focus(){},
    getContext:()=>context, getBoundingClientRect:()=>({left:0,top:0}),
    setPointerCapture(){}, hasPointerCapture:()=>false, releasePointerCapture(){},
    click(){name=this.download;}
  });
  for (const m of template.matchAll(/ id="([^"]+)"/g)) all[m[1]]=element(m[1]);
  const shapeButtons=[...template.matchAll(/ data-shape="([^"]+)"/g)].map(m=>({...element(m[1]),dataset:{shape:m[1]}}));
  const recipe={title:"Escena",id:"campo",count:3,mode:"route"};
  if (custom) recipe.mechanics={steps:[{label:"Llave",requires:[]},{label:"Motor",requires:[1]},{label:"Puerta",requires:[1,2]}]};
  const recipeFile=custom ? "build/lab/campo/editor-q9z2/recipe.json" : undefined;
  all.data.textContent=JSON.stringify({recipe,recipeFile,scene:fixture,palette:{}});
  all.snap.value="1";
  all.grid.checked=true;
  Object.assign(all.viewport,{clientWidth:width,clientHeight:height,scrollLeft:0,scrollTop:0});
  const world=vm.createContext({
    document:{getElementById:id=>all[id],createElement:element,
      querySelectorAll:s=>s.includes("#copy")?[...shapeButtons,all.copy]:shapeButtons},
    window:{addEventListener(k,fn){listeners[k]=fn;},devicePixelRatio:1},
    ResizeObserver:class {observe(){}},Option:class {},Blob,setTimeout(){},
    URL:{createObjectURL(x){blob=x;return "blob:local";},revokeObjectURL(){}}
  });
  new vm.Script(code).runInContext(world);
  const read=s=>vm.runInContext(s,world);
  const scene=()=>JSON.parse(read("JSON.stringify(model)"));
  const change=(k,v)=>{all[k].value=String(v);all[k].valueAsNumber=Number(v);all[k].onchange({target:all[k]});};
  const pointer=(event,x,z)=>{
    const {cx,cy,k}=read("geometry");
    all.map["onpointer"+event]({clientX:cx+x*k,clientY:cy+z*k,button:0,pointerId:24,preventDefault(){}});
  };
  const load=async data=>all.file.onchange({target:{files:[{size:150,text:async()=>JSON.stringify(data)}]}});
  assert.deepEqual(scene(),fixture);
  const source=recipeFile || "build/lab/campo/editor-XXXX/recipe.json";
  assert.equal(all.command.textContent,"python harness.py lab build campo --recipe "+source+" --scene campo-scene.json");
  assert.equal(all.save.disabled,false);
  pointer("down",0,30); pointer("move",4,32); pointer("up",4,32);
  assert.deepEqual(scene().start,{x:4,z:32});
  pointer("down",0,10); pointer("move",0,22); pointer("up",0,22);
  assert.equal(all.save.disabled,true);
  all.undo.onclick();
  assert.equal(all.save.disabled,false);
  all.redo.onclick(); assert.equal(all.save.disabled,true);
  all.undo.onclick(); all.undo.onclick();
  assert.deepEqual(scene(),fixture);
  pointer("down",-20,-10); pointer("move",-12,-12);
  listeners.keydown({key:"Escape"});
  assert.deepEqual(scene(),fixture);
  change("objects",2);
  all.walk.checked=true; all.walk.onchange();
  assert.equal(read("access.route(current()).length-1"),60);
  assert.match(all.message.textContent,/60 studs/);
  const wall=[-31,0,31].map(x=>({x,z:0,w:31,d:2,h:8,color:"#ffffff",shape:"Block",solid:true,material:"Wood"}));
  await load({...fixture,props:wall});
  assert.match(all.message.textContent,/sin acceso/);
  assert.deepEqual(scene(),fixture);
  wall[1].solid=false;
  await load({...fixture,props:wall});
  assert.equal(scene().props.length,3);
  all.undo.onclick();
  assert.deepEqual(scene(),fixture);
  change("objects",2);
  listeners.keydown({target:all.map,key:"ArrowUp",preventDefault(){}});
  assert.equal(scene().targets[1].z,-11);
  change("width",120); change("depth",124); change("width",300);
  assert.equal(scene().width,120); assert.equal(scene().depth,124);
  all.plus.onclick(); all.home.onclick(); all.fit.onclick();
  for (const b of shapeButtons) b.onclick();
  assert.deepEqual(scene().props.map(p=>p.shape),["Block","Ball","Cylinder"]);
  assert.equal(all.save.disabled,false);
  change("w",8); assert.equal(scene().props[2].d,8);
  change("shape","Ball"); assert.equal(scene().props[2].h,8);
  all.copy.onclick(); assert.equal(scene().props.length,4);
  all.remove.onclick(); assert.equal(scene().props.length,3);
  all.undo.onclick(); all.redo.onclick();
  change("objects",5); change("color","#123abc"); change("material","Wood");
  assert.equal(scene().props[1].color,"#123abc");
  assert.equal(scene().props[1].material,"Wood");
  const previous=scene();
  for (const update of [
    {schema:2},{extra:1},{start:{x:0,z:10}},{start:{x:0,z:41}},{start:{x:0,z:24.0001}},
    {targets:fixture.targets.slice(1)}, {props:Array(81).fill(previous.props[0])},
    ...[{shape:"Script"},{solid:"false"},{shape:"Ball",h:8,w:2},{material:"script"},
        {color:"<script>"},{x:0,z:10},{x:45}].map(o=>({props:[{...previous.props[0],...o}]}))
  ]) {
    await load({...fixture,...update});
    assert.deepEqual(scene(),previous);
    assert.match(all.message.textContent,/conservó/);
  }
  await load(fixture); assert.deepEqual(scene(),fixture);
  all.undo.onclick(); assert.deepEqual(scene(),previous);
  all.redo.onclick();
  change("z",24); assert.equal(all.save.disabled,false);
  change("z",23.999); assert.equal(all.save.disabled,true);
  all.undo.onclick();
  all.save.onclick();
  assert.equal(name,"campo-scene.json");
  assert.deepEqual(JSON.parse(await blob.text()),scene());
}
(async()=>{
  for (const [w,h] of [[315,330],[711,540],[1200,700]]) for (const custom of [false,true]) await run(w,h,custom);
  console.log("Editor de escenarios · 6 pruebas de interacción con DOM simulado correctas.");
})().catch(error=>{console.error(error); process.exitCode=1;});

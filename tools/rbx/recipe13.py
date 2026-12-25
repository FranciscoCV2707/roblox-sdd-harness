"""Compila contratos de misión en un módulo Luau acotado. Los textos no son instrucciones."""
import re
from . import director, worldkit


def normalize(items):
    if not isinstance(items,list) or len(items)>24:
        raise ValueError("Usa una lista de hasta 24 encargos.")
    known = set()
    steps = []
    for item in items:
        if not isinstance(item,dict) or set(item)-{"id","label","needs","station","count","hold","wait"}:
            raise ValueError("Acción desconocida.")
        key=director.line(item.get("id"),24)
        needs=item.get("needs",[])
        if (not re.fullmatch("[a-z][a-z0-9_]*",key) or key in known or
                not isinstance(needs,list) or not all(isinstance(k,str) and k in known for k in needs)
                or len(set(needs))!=len(needs)):
            raise ValueError("Identificador duplicado o dependencia no resuelta · "+key)
        steps.append(dict(id=key, label=director.line(item.get("label"),40),
                          station=director.integer(item.get("station",1),1,4),
                          count=director.integer(item.get("count",1),1,20),
                          hold=director.integer(item.get("hold",1),0,6),
                          wait=director.integer(item.get("wait",0),0,20),
                          needs=[next(i for i,x in enumerate(steps,1) if x["id"]==k) for k in needs]))
        known.add(key)
    return steps


def compile_steps(items):
    rows=normalize(items)
    # Los índices pertenecen al compilador. Las claves de usuario solo aparecen como valores.
    cases=[]
    for i,step in enumerate(rows,1):
        condition=" and ".join(f"(progress[{k}] or 0) >= {rows[k-1]['count']}" for k in step["needs"]) or "true"
        cases.append(f'\tif slot == {step["station"]} and (progress[{i}] or 0) < {step["count"]} and {condition} then return {i} end')
    return ("--!strict\nlocal M = {}\nM.steps = "+worldkit._literal(rows)+
            "\nfunction M.next(slot: number, progress: {number}): number?\n"+"\n".join(cases)+
            "\n\treturn nil\nend\nreturn M\n")

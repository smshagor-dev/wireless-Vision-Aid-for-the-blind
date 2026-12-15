"""Exhaustive reachable-state check of a bounded abstract replay machine.

State=(highest auth counter, durable next frame, live authorization).
Operations: auth, frame, restart, failed commit. Tiny serial/counter domains,
one session and one intact store; no crypto, real filesystem or wall time.
"""
import argparse
import json
from collections import deque
from pathlib import Path

MAX_COUNTER=3
MAX_FRAME=3
OPS=[("auth",c,n) for c in range(1,MAX_COUNTER+1) for n in range(MAX_FRAME+1)]
OPS += [("frame",f,0) for f in range(MAX_FRAME+1)]
OPS += [("restart",0,0),("failed_commit",0,0)]


def step(s, op):
    counter, floor, live=s
    kind,a,b=op
    if kind=="restart":
        return (counter,floor,False),False
    if kind=="failed_commit":
        return s,False
    if kind=="auth":
        if a<=counter:
            return s,False
        if b<floor:
            return (a,floor,live),False
        return (a,b,True),True
    if live and a>=floor:
        return (counter,a+1,live),True
    return s,False


def check():
    initial=(0,0,False)
    seen={initial}
    todo=deque([initial])
    transitions=0
    while todo:
        s=todo.popleft()
        for op in OPS:
            t,accepted=step(s,op)
            assert t[0]>=s[0] and t[1]>=s[1],(s,op,t)
            if op[0]=="frame":
                assert accepted==(s[2] and op[1]>=s[1])
                if accepted:
                    assert t[1]>op[1]
            if op[0]=="restart":
                assert not t[2] and t[:2]==s[:2]
            if op[0]=="failed_commit":
                assert not accepted and t==s
            if op[0]=="auth" and accepted:
                assert op[1]>s[0] and op[2]>=s[1] and t[2]
            transitions+=1
            if t not in seen:
                seen.add(t)
                todo.append(t)
    return dict(model="bounded_abstract_durable_admission",states=len(seen),
                transitions=transitions,violations=0,max_counter=MAX_COUNTER,max_frame=MAX_FRAME)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    result=check()
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result))

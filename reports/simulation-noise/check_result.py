"""Recompute every audit figure from result.json's windows and the committed schedules. Stdlib only."""
import json,math,sys,statistics as st
from pathlib import Path
root=Path(sys.argv[1]); bad=[]
def J(p): return json.loads((root/p).read_text())
def close(a,b,what,rel=1e-9):
    if a is None or b is None: ok=a is b
    else: ok=math.isclose(a,b,rel_tol=rel,abs_tol=1e-9)
    if not ok: bad.append((what,a,b))
def ll(t,total,n):   # published joint log-likelihood
    return -total if n==0 else t["L"]["statistic"]
F=lambda v:-math.inf if v is None else v
for r in ("turkiye-eaf","nepal-himalaya"):
    p=root/f"experiments/simulation-noise-{r}/result.json"
    if not p.exists(): print("no result",r); continue
    d=json.loads(p.read_text())
    pub=J(f"reports/protocol/{r}/eval/schedule-{r}-etas-mizrahi.json")["windows"]; nt=J(f"reports/protocol/{r}/eval/schedule-{r}-ntpp.json")["windows"]
    for name,ws in d["windows"].items():
        P=pub if name=="baseline" else nt
        tk,tot=("tests","total_expected") if name=="baseline" else ("benchmark_tests","benchmark_total_expected")
        assert len(ws)==55 and [w["issue_time"] for w in ws]==[x["issue_time"].replace("Z","+00:00") for x in P],"window order"
        S=d["summary"][name]; rep=[];non=[]
        for i,(w,x) in enumerate(zip(ws,P)):
            L=ll(x[tk],x[tot],x["n_target_events"])
            close(w["published"]["log_likelihood"],L,(r,name,i,"published LL")); close(w["published"]["total"],x[tot],(r,name,i,"total"))
            if w["published"]["n_targets"]!=x["n_target_events"]: bad.append((r,name,i,"n"))
            same=w["parameters_reproduced"] and w["rebuilt"]["n_targets"]==x["n_target_events"] and math.isclose(w["rebuilt"]["total"],x[tot],rel_tol=1e-9) and math.isclose(F(w["rebuilt"]["log_likelihood"]),L,rel_tol=1e-9,abs_tol=1e-9)
            if same!=w["reproduced"]: bad.append((r,name,i,"reproduced flag"))
            for t,v in w["published_passed"].items():
                if v!=x[tk][t]["passed"]: bad.append((r,name,i,t,"verdict"))
            (rep if same else non).append(w)
        for lab,g in (("reproduced",rep),("not_reproduced",non)):
            s=S[lab]; n=sum(w["calculated"]["n_targets"] for w in g)
            if not n: print(r,name,lab,"no targets",len(g)); continue
            e=[F(w["calculated"]["log_likelihood"])-F(w["rebuilt"]["log_likelihood"]) for w in g]
            D=math.fsum(e)/n; close(D,s["per_event"],(r,name,lab,"D"))
            b=max(range(len(g)),key=lambda i:g[i]["calculated"]["n_targets"]); nb=n-g[b]["calculated"]["n_targets"]
            Dw=(math.fsum(e)-e[b])/nb if nb else None; close(Dw,s["per_event_without_busiest_window"],(r,name,lab,"D w/o"))
            c=math.fsum(F(w["calculated"]["log_likelihood"]) for w in g)
            sd=[(sum(F(w["reseeded_log_likelihoods"][k]) for w in g)-c)/n for k in range(20)]; fin=[v for v in sd if math.isfinite(v)]
            close(st.mean(fin) if fin else None,s["reseeded_minus_calculated_per_event"]["mean"],(r,name,lab,"seed mean"))
            ts,tc=(math.fsum(w[a]["total"] for w in g) for a in("rebuilt","calculated"))
            close(ts,s["simulated_total"],(r,name,lab,"ts")); close(tc,s["calculated_total"],(r,name,lab,"tc"))
            top=sorted(zip(e,g),key=lambda q:-abs(q[0]))[:4]
            print(f"{r} {name} {lab}: windows {len(g)} targets {n} D={D:+.5f} nats={math.fsum(e):+.3f} without busiest={Dw} busiest={g[b]['issue_time'][:10]} ({g[b]['calculated']['n_targets']})")
            print("   totals sim/calc",round(ts,2),round(tc,2),"seeds finite",len(fin),"of 20; mean",fin and round(st.mean(fin),4),"range",fin and (round(min(fin),4),round(max(fin),4)))
            print("   largest",[(q["issue_time"][:10],q["calculated"]["n_targets"],round(v,3)) for v,q in top])
        ch=[(w["issue_time"][:10],t,v,w["calculated_passed"][t]) for w in rep for t,v in w["published_passed"].items() if v!=w["calculated_passed"][t]]
        if len(ch)!=len(S["verdict_changes"]): bad.append((r,name,"changes"))
        print("   verdict changes",ch); print("   comparisons",{k:{a:(round(z,4) if isinstance(z,float) else z) for a,z in v.items()} for k,v in S["comparisons"].items()})
    print(r,"verdict",d["summary"]["verdict"],"commits",[c[:7] for c in d["code_commits"]],"catalogue",d["catalog_event_hash"][:8])
print("DISAGREEMENTS",len(bad),bad[:10])

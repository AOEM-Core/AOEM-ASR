"""Exchange only data. Compare an external response file without running any peer executable."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"p03i"))
import csd_api as api

SUITE = "asr.csd.vectors/1"
RUN = "asr.csd.replies/1"
TOL = dict(atol=1e-9, rtol=1e-8)
VECTORS = HERE/"vectors.json"


def digest(data):
    raw = json.dumps(data,allow_nan=False,sort_keys=True,separators=(",",":")).encode()
    return hashlib.sha256(raw).hexdigest()


def parse(raw):
    return json.loads(raw.decode("utf-8"),object_pairs_hook=api.unique,
                      parse_float=api.number,parse_constant=api.number)


def save(path, data):
    with path.open("x", encoding="utf-8", newline="\n") as f:
        for line in json.dumps(data,allow_nan=False,ensure_ascii=False,indent=1).splitlines():
            f.write(line+"\n")


def load(path=VECTORS):
    data = parse(path.read_bytes())
    sig = data.pop("sha256")
    if data["format"]!=SUITE or data["tolerance"]!=TOL or digest(data)!=sig:
        raise ValueError("Vector version, tolerance or checksum mismatch")
    return dict(data,sha256=sig)


def request(op,**args):
    return dict(format="csd.request/1",op=op,args=args)


def reference(raw):
    response,code = api.respond(raw.encode())
    return dict(exit=code,reply=parse(response.encode()))


def local(data):
    cases = {}
    for key,item in data["cases"].items():
        wire = item["wire"] if "wire" in item else json.dumps(item["request"],ensure_ascii=False)
        proc = subprocess.run([sys.executable,"-I","-B",api.__file__],
                              input=wire.encode(),capture_output=True,timeout=60)
        cases[key] = dict(exit=proc.returncode,reply=parse(proc.stdout))
    return dict(format=RUN,suite_sha256=data["sha256"],cases=cases)


def compare(actual,expected,where):
    """Only real, floating-point leaves use tolerance. Integers and booleans stay distinct."""
    if type(expected) is float:
        if (type(actual) in (float,int) and math.isfinite(actual)
                and abs(actual-expected)<=TOL["atol"]+TOL["rtol"]*abs(expected)):
            return
    elif type(actual) is type(expected):
        if isinstance(actual,dict) and actual.keys()==expected.keys():
            for key in expected:
                compare(actual[key],expected[key],where+"."+key)
            return
        if isinstance(actual,list) and len(actual)==len(expected):
            for i,(a,e) in enumerate(zip(actual,expected)):
                compare(a,e,f"{where}[{i}]")
            return
        if actual==expected:
            return
    raise ValueError(where+" mismatch")


def independent(entry,case,key):
    """Check a fitted program on fresh inputs without matching the reference discovery order."""
    api.fields(entry,("exit","reply"))
    api.fields(entry["reply"],("format","ok","result"))
    compare(entry["exit"],0,key)
    compare(entry["reply"]["ok"],True,key)
    compare(entry["reply"]["format"],api.RESPONSE,key)
    p = entry["reply"]["result"]
    task = case["request"]["args"]["task"]
    compare(p["variables"],sorted(task["train"]["x"]),key+".variables")
    # The solver can omit unused imports but cannot invent new aliases or bindings.
    allowed = {r["as"]:r for r in task.get("imports",[])}
    for row in p["imports"]:
        compare(row,allowed[row["as"]],key+".imports")
    stats = p["evidence"]
    compare(stats["max_programs"],task.get("max_programs"),key+".budget")
    compare(stats["affine_rank"],len(p["variables"])+1,key+".rank")
    compare(stats["train_mean"],sum(task["train"]["y"])/len(task["train"]["y"]),key+".mean")
    for split,sample in (("train",task["train"]),("validation",task["validation"]),("test",case["test"])):
        pred = api.invoke("predict",dict(program=p,x=sample["x"]))
        compare(pred,sample["y"],key+"."+split)
    outcome = api.invoke("evaluate",dict(program=p,test=case["test"]))
    compare(outcome["status"],"recovered",key+".outcome")


def verify(data,run):
    api.fields(run,("format","suite_sha256","cases"))
    compare(run["format"],RUN,"format")
    compare(run["suite_sha256"],data["sha256"],"suite_sha256")
    api.fields(run["cases"],data["cases"])
    counts = Counter()
    for key,case in data["cases"].items():
        kind = case["category"]
        entry = run["cases"][key]
        if kind=="search":
            independent(entry,case,key)
        else:
            compare(entry,case["expected"],key)
            if kind=="binding":
                for obj in entry["reply"]["result"]:
                    api.fragment(obj.get("fragment",obj))
        counts[kind]+=1
    return dict(verified=dict(counts),search_path="not_observed",suite_sha256=data["sha256"])


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    args = parser.add_mutually_exclusive_group()
    args.add_argument("--record",type=Path,help="save a local reference run to a new file")
    args.add_argument("--verify",type=Path,help="check a response file against local vectors")
    cli = parser.parse_args()
    data = load()
    run = parse(cli.verify.read_bytes()) if cli.verify else local(data)
    result = verify(data,run)
    if cli.record:
        save(cli.record,run)
    print(json.dumps(result))

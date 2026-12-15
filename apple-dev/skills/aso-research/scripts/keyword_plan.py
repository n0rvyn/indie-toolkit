"""Audit a candidate ledger and compare incremental query coverage per visible pair."""
import argparse
import json
from pathlib import Path
from positioning import analyze, contains, norm, required


def size(words):
    return len(','.join(words).encode('utf8'))


def plan(brief, ledger, paths=None, snapshots=()):
    options, samples = analyze(brief, paths)
    weeks = {}
    for s in snapshots:
        if s["country"].lower() != brief["store"].lower() or not s["discovery"].get(s["control"]):
            raise ValueError("unverified popularity market or control")
        key = s["genre"] + "/" + s["week"]
        if key in weeks:
            raise ValueError("duplicate window")
        weeks[key] = s["exact"]
    seen = set()
    original = {norm(w) for o in options for w in o["tokens"]}
    excluded = [*brief.get("exclude", []), *brief.get("reserved", []),
                *(p["name"] for p in brief["peers"])]
    rejected = {norm(w) for w in ledger["priorRejected"]}
    entries = {}
    for row in ledger["pool"]:
        word = required(row, "word")
        key = norm(word)
        if key in seen or word != word.strip() or ',' in key or len(key) < 2:
            raise ValueError("duplicate, short or malformed word: "+word)
        seen.add(key)
        status = row["status"]
        if status not in ("support", "test", "reject"):
            raise ValueError("invalid decision")
        required(row, "reason")
        if status != "reject":
            required(row, "proof")
            required(row, "languageSource")
            if key in rejected:
                required(row, "newEvidence")
            if any(contains(word, x) for x in excluded):
                raise ValueError("blocked keyword: "+word)
        entries[word] = row
    if (original | rejected) - seen:
        raise ValueError("missing decisions: "+str(sorted((original | rejected)-seen)))
    if not seen - original - rejected:
        raise ValueError("expand beyond existing field sets")
    jobs = {}
    for job in ledger["searches"]:
        term = required(job, "term")
        required(job, "source")
        if term in jobs or job["intent"] not in ("primary", "secondary"):
            raise ValueError("duplicate or invalid query")
        if not job["words"] or not all(w in entries for w in job["words"]):
            raise ValueError("unmapped query: "+term)
        if not all(contains(term, w) or job.get("variantReason") for w in job["words"]):
            raise ValueError("justify nonliteral query mapping: "+term)
        if any(contains(term, w) for w in brief.get("exclude", [])):
            raise ValueError("keep negative controls outside eligible searches")
        jobs[term] = job
    if not jobs:
        raise ValueError("missing search research")
    mapped = {w for j in jobs.values() for w in j["words"]}
    if any(w not in mapped and e["status"] != "reject" for w,e in entries.items()):
        raise ValueError("unmapped candidate")
    evidence = {}
    for t in jobs:
        evidence[t] = dict(search=jobs[t], catalog=samples.get(t), demand={
            k: data.get(t, 'not queried') for k,data in weeks.items()})
    results = {}
    for opt in options:
        visible = [opt["fields"][k] for k in ("name","subtitle")]
        def present(w):
            return any(contains(v, w) for v in visible)
        blocked = {w: "visible" if present(w) else e["reason"] for w,e in entries.items()
                   if present(w) or e["status"] == "reject"}
        def covered(words):
            keys = {norm(w) for w in words}
            return {t for t,j in jobs.items() if all(present(w) or norm(w) in keys for w in j["words"])
                    and all(present(w) for w in j.get("requiresVisible", []))}
        def summary(words):
            return dict(csv=','.join(words), bytes=size(words), remaining=100-size(words),
                        queries=sorted(covered(words)-covered([])))
        selected = []
        steps = []
        def valid(words):
            families = [entries[w].get("family", norm(w)) for w in words]
            return size(words) <= 100 and len(set(families)) == len(words)
        for phase in ("support", "test"):
            while True:
                moves = []
                for term,j in jobs.items():
                    extra = list(dict.fromkeys(w for w in j["words"] if not present(w) and w not in selected))
                    if not extra or any(w in blocked or (phase == 'support' and entries[w]["status"] == 'test') for w in extra):
                        continue
                    after = selected + extra
                    if not valid(after):
                        continue
                    gain = covered(after) - covered(selected)
                    if term not in gain:
                        continue
                    primary = sum(jobs[t]["intent"] == "primary" for t in gain)
                    moves.append(((-primary,-len(gain),size(after),term),after,sorted(gain)))
                if not moves:
                    break
                _,after,gain = min(moves)
                steps.append(dict(phase=phase, add=after[len(selected):], cost=size(after)-size(selected), gain=gain))
                selected = after
            if phase == "support":
                core = summary(selected)
        swaps = []
        for removed in selected:
            keep = [w for w in selected if w != removed]
            for term,j in jobs.items():
                if term in covered(selected):
                    continue
                trial = list(dict.fromkeys(keep + [w for w in j["words"] if not present(w)]))
                if removed in trial or set(trial).intersection(blocked) or not valid(trial) or term not in covered(trial):
                    continue
                swaps.append(dict(remove=removed, trial=summary(trial),
                                  gain=sorted(covered(trial)-covered(selected)),
                                  loss=sorted(covered(selected)-covered(trial))))
        def stop_reason(word):
            if word in blocked:
                return blocked[word]
            reasons = set()
            for j in jobs.values():
                if word not in j["words"]:
                    continue
                trial = list(dict.fromkeys(selected+[w for w in j["words"] if not present(w)]))
                if any(not present(w) for w in j.get("requiresVisible", [])):
                    reasons.add("requires visible companion")
                elif any(w in blocked for w in trial):
                    reasons.add("blocked companion")
                elif size(trial) > 100:
                    reasons.add(f"bundle over budget (bytes: {size(trial)-100})")
                elif not valid(trial):
                    reasons.add("family conflict")
                else:
                    raise ValueError("unexplained unused space")
            return sorted(reasons)
        omitted = {w: dict(cost=size(selected+[w])-size(selected),reason=stop_reason(w),
                    queries=[t for t,j in jobs.items() if w in j["words"]])
                   for w in entries if w not in selected}
        selected_keys = {norm(w) for w in selected}
        results[opt["id"]] = dict(input=summary(opt["tokens"]) if opt["fields"]["keywords"] is not None else None,
            visibleOnly=sorted(covered([])), support=core, expanded=summary(selected), steps=steps,
            omitted=omitted, swaps=swaps, shortReview=[w for w in selected if len(w)<3],
            removed=[w for w in opt["tokens"] if norm(w) not in selected_keys])
    return dict(pool=entries, market=brief["store"], platform=brief["platform"], evidence=evidence,
                unsampled=[t for t in jobs if t not in samples], options=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("brief")
    parser.add_argument("ledger")
    parser.add_argument("--samples", nargs=2)
    parser.add_argument("--ads", nargs="+", default=[])
    args = parser.parse_args()
    def read(path):
        return json.loads(Path(path).read_text(encoding="utf8"))
    print(json.dumps(plan(read(args.brief), read(args.ledger), args.samples, map(read,args.ads)),
                     ensure_ascii=False, indent=2))

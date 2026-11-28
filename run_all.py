import json, os, sys
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
from fvcore import certificate
from test import lemmas, run_c_exhaustive, gen_obligations, smoke_cbmc

print("[1/4] Arithmetic lemmas (full contract range)")
L = [p.to_dict() for p in lemmas.all_lemmas()]
print("[2/4] Real C: exhaustive + ASan/UBSan, and mutants")
C, mut, _ =  run_c_exhaustive.run(verbose=True)
 print("[3/4] CBMC/SMT-LIB obligations: generation + smoke with gcc")
 gen_obligations.generate()
 smoke = smoke_cbmc.run()
 print("[4/4] autoheal + FormalVerifier (`mean` function)")
 sys.path.insert(0, os.path.join(ROOT, "examples"))
 import demo_autoheal_formal as d
 from integration.formal_autoheal import FormalVerifier
 fv = FormalVerifier({"mean": d.PROOF})
 rej, acc = fv.verify(d.TRICKY, d.SPEC), fv.verify(d.GOOD, d.SPEC)

 files = [os.path.join(ROOT, f) for f in (
     "upstream/commonweave_zero/c_src/matmul.c", "upstream/commonweave_zero/c_src/stats.c", "upstream/commonweave_zero/c_src/stats.h",
     "upstream/commonweave_zero/contracts/matmul.yaml", "upstream/commonweave_zero/contracts/stats.yaml",
     "proofs/c_exhaustive/harness.c", "proofs/lemmas.py", "fvcore/exhaustive.py", "fvcore/intervals.py")]
 files = [os.path.relpath(f) for f in files]
 unrun = [f"obligations/cbmc/*.c (CBMC not run: {len(smoke)} harnesses compile and pass smoke with gcc)",
          "obligations/smt2/*.smt2 (Z3 not executed:  5 obligations)"]
 cert = certificate.build(L + C + acc.proofs, files, unrun, key=os.environ.get("FV_KEY", "").encode() or None)
 cert["mutation_check"] = mut
 cert["autoheal_demo"] = {"bad_patch_rejected": not rej.ok, "counterexample": rej.failures[:1], "correct_patch_accepted": acc.ok}
 cert["smoke_cbmc"] = [{"file": n, "ok": ok} for n, ok, _ in smoke]
 os.makedirs(os.path.join(ROOT, "report"), exist_ok=True)
 json.dump(cert, open(os.path.join(ROOT, "report", "certificate.json"), "w"), indent=2,  ensure_ascii=False)

 ok = (cert["summary"]["refuted"] == 0 and not mut["survived"] and all(o for _, o, _ in smoke) and not rej.ok and acc.ok)
 lines = ["# Verification summary", "", f"PROVEN tests: **{cert['summary']['proven']}**, REFUTED: **{cert['summary']['refuted']}**",
          f"Mutants detected: **{mut['killed']}/{mut['total']}**", "",
          "| Test | Type | Status | Cases | Statement |", "|---|---|---|---|---|"]
 for p in cert["proofs"]:
     lines.append(f"| {p['name']} |  {p['kind']} |  {p['status']} |  {p['cases']} |  {p['statement'][:140].replace('|','/')} |")
 lines += ["", "## Not run in this session", *[f"- {u}" for u in unrun], "", "## NOT tested", *[f"- {n}" for n in cert["not_proven"]]]
 open(os.path.join(ROOT, "report", "SUMMARY.md"), "w").write("\n".join(lines) + "\n")
 print("\nRESULT:", "EVERYTHING OK" if ok else "THERE ARE FAULTS", "| proven", cert["summary"]["proven"], "refuted", cert["summary"]["refuted"])
 sys.exit(0  if ok else 1)

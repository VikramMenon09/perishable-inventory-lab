"""Exercise the installed console and isolated module outside the checkout."""
from fractions import Fraction
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import perishable_inventory_lab

root = Path(__file__).resolve().parents[1]
assert not Path(perishable_inventory_lab.__file__).resolve().is_relative_to(root)
assert version("perishable-inventory-lab") == "0.1.0"
command = shutil.which("perishable-inventory")
assert command, "Installed console command is unavailable"
raw = (root / "examples/bakery.json").read_bytes()
with tempfile.TemporaryDirectory() as directory:
    cwd = Path(directory)
    source = cwd / "scenario.json"
    source.write_bytes(raw)
    def run(prefix, *args):
        return subprocess.run([*prefix, *map(str,args)],cwd=cwd,capture_output=True)
    console = run([command], "compare", source, "--format", "json")
    module = run([sys.executable,"-I","-m","perishable_inventory_lab"], "compare", source,"--format","json")
    assert console.returncode == module.returncode == 0, (console.stderr,module.stderr)
    assert console.stdout == module.stdout
    report = json.loads(console.stdout)
    assert report["source"]["sha256"] == sha256(raw).hexdigest()
    assert report["source"]["text"].encode() == raw
    result=report["result"]
    assert result["max_expected_margin_order_quantities"] == [4]
    assert result["nondominated_order_quantities"] == [0,2,3,4]
    ratio=lambda x: Fraction(int(x["numerator"]),int(x["denominator"]))
    assert [ratio(x["expectations"]["gross_margin"]) for x in result["quantities"]] == [Fraction(0),Fraction(6),Fraction(43,6),Fraction(25,3),Fraction(35,6)]
    assert [ratio(x["expectations"]["total_kg_co2e"]) for x in result["quantities"]] == [Fraction(0),Fraction(2),Fraction(91,30),Fraction(61,15),Fraction(31,6)]
    text=run([command],"compare",source)
    assert text.returncode==0 and b"43/6" in text.stdout and text.stdout.count(b"Demand-case ledger:")==5
    out=cwd/"new.json"
    good=run([command],"compare",source,"--format","json","--output",out)
    assert good.returncode==0 and good.stdout==b"" and out.read_bytes()==console.stdout
    for target in [out,source]:
        prior=target.read_bytes();failed=run([command],"compare",source,"--output",target)
        assert failed.returncode==2 and target.read_bytes()==prior
    bad=cwd/"bad.json";bad.write_bytes(b'{"schema_version":true}')
    refused=run([command],"compare",bad,"--output",cwd/"absent.json")
    assert refused.returncode==2 and not (cwd/"absent.json").exists() and b"Traceback" not in refused.stderr
print("PASS: installed console/module, exact worked margins/emissions, complete ledgers, provenance, text, output preservation and invalid input")

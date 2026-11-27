.PHONY: test demo demo-kill replay clean

test:
	python -m pytest tests/ -v

demo:
	python main.py demo --mode mock

demo-kill:
	python main.py demo --mode mock --trigger-kill

replay:
	python main.py replay traces/audit_ledger.jsonl

clean:
	python -c "import shutil, os; shutil.rmtree('workspace/sandbox', ignore_errors=True)"

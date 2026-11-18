# Development validation — NOT E3's result

These artifacts come from `run.py --dev`, on **development seeds**, and exist
only to show the runner works end to end before it was pointed at the test
seeds. Their own `stdout.txt` names the seed range on its second line.

**No number in this folder may be reported as E3's result**, in the dossier, in
a presentation, or anywhere else. E3's result is the run over test seeds
5200-5599, which writes to the parent directory. The pre-registration
(`experiments/E3_decisions/PREREG.md`) commits to that range and to nothing
else.

Kept rather than deleted because it is the evidence that the runner was
validated before the test run, which is the ordering the pre-registration
discipline depends on. A reader checking whether the test run was the first
contact with those seeds should be able to see that it was.

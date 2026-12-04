"""bench/score.py: the score of a bench whose results are samples of a model.

A model gives another answer on each run, so one run shows little. A bench runs each fixture
several times (each run is one sample, see WRAITER_SAMPLE in agents.py), and each
expectation of a fixture passes in a part of the runs. The score of the bench is the part of
all the checks (each expectation in each run) that passed. The bench passes when its score
is at the target or more.
"""
import sys


class Score:
    def __init__(self):
        self.checks = {}  # (fixture, expectation) -> [passed in run 1, run 2, ...]

    def add(self, fixture, expectation, passed):
        self.checks.setdefault((fixture, expectation), []).append(bool(passed))

    def report(self, target):
        """Prints each expectation that did not pass in each run, and the score. True when the score is at the target."""
        flaky = [(k, v) for k, v in self.checks.items() if not all(v)]
        if flaky:
            print("\nexpectations that did not pass in each run:")
            for (fixture, expectation), v in sorted(flaky, key=lambda x: sum(x[1]) / len(x[1])):
                print(f"  {sum(v)}/{len(v)}  {fixture}: {expectation}")
        passed = sum(sum(v) for v in self.checks.values())
        total = sum(len(v) for v in self.checks.values())
        score = passed / total if total else 1.0
        verdict = "pass" if score >= target else "FAIL"
        print(f"\nscore {score:.1%} ({passed}/{total} checks, {len(self.checks)} expectations), "
              f"target {target:.0%}: {verdict}")
        return score >= target


def options(argv, choices):
    """The words of `argv` that are in `choices`, and the values of --runs and --target."""
    words, runs, target, i = [], 3, 0.9, 0
    while i < len(argv):
        if argv[i] in ("--runs", "--target") and i + 1 < len(argv):
            if argv[i] == "--runs":
                runs = int(argv[i + 1])
            else:
                target = float(argv[i + 1])
            i += 2
        elif argv[i] in choices:
            words.append(argv[i])
            i += 1
        else:
            sys.exit(f"unknown option: {argv[i]}")
    return words, runs, target

"""Run a suite in a random order with a time limit for each test, and keep its report apart from its other output.

TEST_SEED repeats an order. TEST_BUDGET_SECONDS is the limit for one test, 20 without it.
"""

import faulthandler
import io
import os
import random
import signal
import sys
import unittest

BUDGET = int(os.environ.get("TEST_BUDGET_SECONDS") or 20)
CLEANUP = 10  # seconds a test over its limit has to stop what it started


class OverBudget(BaseException):
    """Not an Exception: no handler of a test or of the code under test may take it for its own."""


class Result(unittest.TextTestResult):
    def startTest(self, test):
        super().startTest(test)
        self.stopped = False
        signal.signal(signal.SIGALRM, self.stop_test)
        signal.setitimer(signal.ITIMER_REAL, BUDGET, CLEANUP)

    def stop_test(self, *_):
        if self.stopped:
            faulthandler.dump_traceback()
            os._exit(1)
        self.stopped = True
        raise OverBudget(f"stopped after {BUDGET} seconds, the limit of one test (TEST_BUDGET_SECONDS)")

    def stopTest(self, test):
        signal.setitimer(signal.ITIMER_REAL, 0)
        super().stopTest(test)


class Runner(unittest.TextTestRunner):
    resultclass = Result

    def __init__(self, **options):
        # unittest -q still prints the count, time and OK. Only buffer the runner's own stream.
        self.report = io.StringIO() if options["verbosity"] == 0 and options.get("durations") is None else None
        super().__init__(stream=self.report, **options)

    def run(self, test):
        result = super().run(test)
        clean = result.wasSuccessful() and result.testsRun and not result.skipped and not result.expectedFailures
        if self.report and not clean:
            sys.stderr.write(self.report.getvalue())
        return result


class Loader(unittest.TestLoader):
    def __init__(self, seed):
        super().__init__()
        self.random = random.Random(seed)

    def shuffled(self, suite):
        def tests(part):
            for item in part:
                yield from tests(item) if isinstance(item, unittest.TestSuite) else (item,)
        found = list(tests(suite))
        self.random.shuffle(found)
        return self.suiteClass(found)

    def loadTestsFromModule(self, *args, **options):
        return self.shuffled(super().loadTestsFromModule(*args, **options))

    def loadTestsFromNames(self, *args, **options):
        return self.shuffled(super().loadTestsFromNames(*args, **options))


def main(**options):
    seed = int(os.environ.get("TEST_SEED") or random.SystemRandom().getrandbits(32))
    print("seed", seed, flush=True)
    unittest.main(testRunner=Runner, testLoader=Loader(seed), **options)

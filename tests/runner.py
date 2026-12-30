"""Keep unittest's reports separate from warnings and other output of the checks."""

import io
import sys
import unittest


class Runner(unittest.TextTestRunner):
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


def main(**options):
    unittest.main(testRunner=Runner, **options)

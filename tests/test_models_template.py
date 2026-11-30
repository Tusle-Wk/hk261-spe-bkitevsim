"""Template: every model author copies this file and tests their own model.

    cp tests/test_models_template.py tests/test_event_loop.py
    (then replace ReferenceServer by your class)

Run:  python3 -m unittest tests.test_event_loop -v
"""
import unittest

from sysmodel.checks import check_model_invariants
from sysmodel.models.reference import ReferenceServer as MyServer   # <- change this line


class MyModelTest(unittest.TestCase):
    def test_basic_invariants(self):
        check_model_invariants(MyServer)

    # Add tests that are specific to your mechanism, for example:
    #  * event loop      : a long CPU burst delays every request behind it
    #  * kernel threads  : with thread_limit=1 the model behaves like one request at a time, I/O included
    #  * virtual threads : with huge I/O times the number of requests in the system keeps growing without CPU being busy


if __name__ == "__main__":
    unittest.main()

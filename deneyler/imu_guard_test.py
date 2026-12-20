"""State machine tests prior to any controller hookup."""
import unittest
from imu_guvenlik import Detector


class GateTest(unittest.TestCase):
    def test_single_emit_until_quiet(self):
        guard=Detector(.84,.5,3,2)
        self.assertEqual([guard.push(.95,.9) for _ in range(8)].count(True),1)
        for _ in range(7):
            self.assertFalse(guard.push(.10,.1))
        self.assertFalse(guard.push(.95,.9))
        for _ in range(8):
            self.assertFalse(guard.push(.10,.1))
        self.assertEqual([guard.push(.95,.9) for _ in range(8)].count(True),1)

    def test_spike_and_disagreement_do_not_fire(self):
        guard=Detector(.84,.50,3,2)
        self.assertFalse(any(guard.push(a,b) for a,b in
            ((.1,.1),(.99,.9),(.1,.1),(.95,.01),(.95,.01),(.95,.01))))

    def test_reset_does_not_carry_history(self):
        guard=Detector(.84,.50,3,2)
        guard.push(.95,.95)
        guard.push(.95,.95)
        guard.reset()
        self.assertFalse(guard.push(.95,.95))
        self.assertFalse(guard.push(.95,.95))
        self.assertTrue(guard.push(.95,.95))


if __name__=="__main__":
    unittest.main()

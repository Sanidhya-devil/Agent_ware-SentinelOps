"""Tests for SentinelOps Emergency Kill Switch."""

import pytest
from sentinelops.safety.kill_switch import KillSwitch, EmergencyHaltException

def test_kill_switch_lifecycle():
    """Verify kill switch state changes and raises EmergencyHaltException."""
    KillSwitch.reset()
    assert not KillSwitch.is_triggered()

    with pytest.raises(EmergencyHaltException, match="Execution halted by Kill Switch"):
        KillSwitch.trigger("Test Trigger")

    assert KillSwitch.is_triggered()

    # Reset
    KillSwitch.reset()
    assert not KillSwitch.is_triggered()

setpoint = 85
setpoint = min(setpoint + 1, 85)
assert setpoint == 85

setpoint = 60
setpoint = max(setpoint - 1, 60)
assert setpoint == 60

setpoint = 72
setpoint = min(setpoint + 1, 85)
assert setpoint == 73

setpoint = max(setpoint - 1, 60)
assert setpoint == 72

print("All setpoint limit tests passed.")

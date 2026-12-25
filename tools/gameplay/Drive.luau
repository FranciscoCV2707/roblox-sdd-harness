--!strict
-- El servidor calcula la posición. El cliente solo propone aceleración y dirección.
local Drive = {}
export type State = {
	x: number,
	z: number,
	yaw: number,
	speed: number,
	gas: number,
	steer: number,
	nextGate: number,
	lastStep: number,
	lastInput: number,
}
Drive.gates = {
	{ x = -30, z = -24 },
	{ x = 30, z = -24 },
	{ x = 7, z = 17 },
}
function Drive.new(x: number, now: number): State
	return {
		x = x,
		z = 30,
		yaw = 0,
		speed = 0,
		gas = 0,
		steer = 0,
		nextGate = 1,
		lastStep = now,
		lastInput = now - 1,
	}
end
function Drive.input(s: State, gas: number, steer: number, now: number): boolean
	if
		not (
			math.abs(gas) <= 1
			and math.abs(steer) <= 1
			and now < math.huge
			and now >= s.lastStep
			and now - s.lastInput >= 0.045
		)
	then
		return false
	end
	s.lastInput, s.gas, s.steer = now, gas, steer
	return true
end
function Drive.step(s: State, now: number, tuning: number?): boolean
	if not (now > s.lastStep and now < math.huge) then
		return false
	end
	local dt = math.min(0.1, now - s.lastStep)
	s.lastStep = now
	if now - s.lastInput > 0.35 then
		s.gas, s.steer, s.speed = 0, 0, 0
	end
	local target = s.gas * (if s.gas > 0 then 30 + math.clamp(tuning or 0, 0, 3) * 3 else 16)
	local dv = dt * (if math.abs(target) > math.abs(s.speed) then 33 else 54)
	s.speed += math.clamp(target - s.speed, -dv, dv)
	-- Un aerodeslizador puede girar incluso si está detenido contra el borde.
	s.yaw = (s.yaw + 2.5 * dt * s.steer) % (2 * math.pi)
	local nx = s.x + math.sin(s.yaw) * dt * s.speed
	local nz = s.z - math.cos(s.yaw) * dt * s.speed
	s.x, s.z = math.clamp(nx, -47, 47), math.clamp(nz, -47, 42)
	if s.x ~= nx or s.z ~= nz then
		s.speed = 0
	end
	local gate = Drive.gates[s.nextGate]
	if (s.x - gate.x) ^ 2 + (s.z - gate.z) ^ 2 > 36 then
		return false
	end
	s.nextGate = s.nextGate % #Drive.gates + 1
	return s.nextGate == 1
end
return Drive

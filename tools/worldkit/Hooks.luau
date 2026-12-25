--!strict
-- Offline sessions. A persistence adapter may replace the entire module at build time.
local Hooks = {}
function Hooks.join(_player: Player): boolean
	return true
end
function Hooks.ready(_player: Player): boolean
	return true
end
function Hooks.progress(
	_player: Player,
	_index: number,
	_score: number,
	_inventory: number,
	_won: boolean,
	_reward: number
)
end
function Hooks.leave(_player: Player) end
return Hooks

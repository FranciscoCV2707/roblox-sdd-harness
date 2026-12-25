--!strict
-- La generación no activa las ventas. Comprueba universo, IDs, licencias y recompensas.
export type Product = { key: string, label: string, id: number, version: number, amount: number }
export type Pass = { key: string, label: string, id: number }
local catalog: { enabled: boolean, universe: number, products: { Product }, passes: { Pass } } = {
	enabled = false,
	universe = 0,
	products = {},
	passes = {},
}
return catalog

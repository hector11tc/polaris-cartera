# polaris-cartera

`cartera.json` alimenta el widget "Cartera Polaris".

URL para el widget: https://raw.githubusercontent.com/hector11tc/polaris-cartera/main/cartera.json

Una tarea programada lo actualiza desde IBKR los días laborables sobre las 09:17, las 13:17 y las 17:47 (hora de Madrid) con `scripts/actualizar.py`. El script solo cambia `cantidad`, `coste_eur`, `valor_eur`, `pnl_eur`, `efectivo_eur` y `actualizado`, y nunca toca `capital_aportado_eur`.

Formato: versión 2. Cada posición incluye su valor de mercado (`valor_eur`) y su ganancia o pérdida (`pnl_eur` = `valor_eur` − `coste_eur`) en el momento que indica `actualizado` (hora de Madrid).

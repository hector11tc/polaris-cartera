# polaris-cartera

`cartera.json` alimenta el widget "Cartera Polaris".

URL para el widget: https://raw.githubusercontent.com/hector11tc/polaris-cartera/main/cartera.json

Una tarea programada lo actualiza desde IBKR los días laborables a las 09:30 y a las 18:00 (hora de Madrid) con `scripts/actualizar.py`. El script solo cambia `cantidad`, `coste_eur`, `efectivo_eur` y `actualizado`, y nunca toca `capital_aportado_eur`.

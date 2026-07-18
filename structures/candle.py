from dataclasses import dataclass
from typing import Sequence

from structures.trade import Trade


@dataclass(slots=True)
class Candle:
    open: float = 0.0
    close: float = 0.0
    high: float = 0.0
    low: float = 0.0
    volume: float = 0.0
    timestamp: int = 0


def generateCandles(
    trade_series: Sequence[Trade], time_frame: int = 300
) -> list[Candle]:

    if not trade_series:
        return []

    candle_list = []

    first_trade = trade_series[0]

    candle = Candle(
        open=first_trade.price,
        close=first_trade.price,
        high=first_trade.price,
        low=first_trade.price,
        volume=first_trade.volume,
        timestamp=first_trade.timestamp,
    )

    # Exemplo usando o timestamp de 1784126192
    timestamp_seconds = first_trade.timestamp

    # 5947087 o periodo desse candle qulaquer coisa fora dele já é um novo candle, 
    # flour division arredonda para baixo então sempre teremos um resultado aproximado.
    # Variações mínimas serão notadas. 
    prev_candle_period = timestamp_seconds // time_frame

    # 1784126100 Tempo em que abriu esse candle                92 = o resto do prev_candle_period 
    prev_candle_timestamp = timestamp_seconds - (timestamp_seconds % time_frame)

    for trade in trade_series[1:]:
        timestamp_seconds = trade.timestamp

        cur_candle_period = timestamp_seconds // time_frame
        cur_candle_timestamp = timestamp_seconds - (timestamp_seconds % time_frame)

        # Mudou o quociente da divisão, então
        # estamos em um novo período. Fecha o candle
        # atual e abre um novo.

        # Tempos Unix progridem positivamente, então
        # e de se esperar que um periodo sucessor
        # seja sempre maior que seu precessor.

        if prev_candle_period < cur_candle_period:
            candle_list.append(candle)  # Adiciona o primeiro candle criado
            candle = Candle(
                open=trade.price,
                close=trade.price,
                high=trade.price,
                low=trade.price,
                volume=trade.volume,
                timestamp=trade.timestamp,
            )

            prev_candle_period = cur_candle_period
            prev_candle_timestamp = cur_candle_timestamp
            continue

        if cur_candle_timestamp < prev_candle_timestamp:
            raise RuntimeError(
                "Série temporal corrompida: os trades não estão em ordem cronológica."
            )

        candle.low = candle.low if candle.low < trade.price else trade.price
        candle.high = candle.high if candle.high > trade.price else trade.price
        candle.close = trade.price
        candle.volume += trade.volume

    candle_list.append(candle)

    return candle_list

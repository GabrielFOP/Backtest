from dataclasses import dataclass

@dataclass(frozen=True, slots=True)
class Trade:
    id: int 
    price: float
    volume: float
    taker_side: int  #'BUY' = 1 'SELL' = 0 
    timestamp: int 



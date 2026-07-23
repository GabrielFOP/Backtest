from structures.api import API
from structures.trade import Trade
from typing import List
from utils.date_converter import iso_to_unix_timestamp_ns

class FoxBitDataLoad(API):
    def __init__(self, market_symbol: str = "btcbrl"):
        self.name = "foxbit"
        self.url = "https://api.foxbit.com.br/rest/v3/"
        self.path = f"markets/{market_symbol}/trades/history"
        self.payload = {}

def  dataframe_to_trades (df) -> List[Trade]:
        
    if df.empty:
        return []

    data_dicts = df.to_dict('records')

    result = [
        Trade(      id=item['id'],
                    price=item['price'],
                    volume=item['volume'],
                    taker_side=1 if item['taker_side'] == 'BUY' else 0, 
                    timestamp=iso_to_unix_timestamp_ns(item['created_at'])
                ) for item in data_dicts
    ]

    return result
        


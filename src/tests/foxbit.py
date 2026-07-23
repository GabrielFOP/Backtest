from pprint import pprint

from data.get_data_foxbit import FoxBitDataLoad, dataframe_to_trades
from structures.candle import generateCandles
from structures.marketdatamanager import MarketDataManager


def main():
    market_symbol = "btcbrl"
    start_date = "2026-02-01"
    end_date = "2026-02-02"

    foxbit_api = FoxBitDataLoad(market_symbol=market_symbol)

    manager = MarketDataManager(storage_dir="./_marketdata")

    print("Obtendo dados...")

    df_trades = manager.get_historical_trades(
        api_client=foxbit_api,
        symbol=market_symbol,
        start_date=start_date,
        end_date=end_date,
    )

    print("Convertendo para objetos Trade")
    timeseries = dataframe_to_trades(df_trades)
    timeseries.sort(key=lambda trade: trade.timestamp)

    print("Gerando candles...")
    candles = generateCandles(trade_series=timeseries)

    pprint(candles[:5])
    print(f"Total de candles criados: {len(candles)}")


if __name__ == "__main__":
    main()

from pathlib import Path

import pandas as pd
from pandas.core.arrays.timedeltas import timedelta
from pandas.io.sql import date

from structures.api import API


class MarketDataManager:
    def __init__(self, storage_dir: str = "./market_data"):
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)

    def get_historical_trades(
        self, api_client: API, symbol: str, start_date: str, end_date: str
    ) -> pd.DataFrame:
        dates_to_fetch = [
            ts.date() for ts in pd.date_range(start=start_date, end=end_date)
        ]

        missing_dates = []
        for d in dates_to_fetch:
            file_path = self._get_file_path(symbol, d)
            if not file_path.exists():
                missing_dates.append(d)

        if missing_dates:
            print(
                f"[{symbol}] Encontrados {len(missing_dates)} dias faltantes. Iniciando download..."
            )
            for d in missing_dates:
                self._download_daily_data(api_client, symbol, d)
        else:
            print(
                f"[{symbol}] Todos os dados de {start_date} a {end_date} já estão em cache!"
            )

        return self._load_data_range(symbol, dates_to_fetch)

    def _get_file_path(self, symbol: str, target_date: date) -> Path:
        return (
            self.storage_dir
            / f"trades_{symbol}_{target_date.strftime('%Y-%m-%d')}.parquet"
        )

    def _get_empty_marker_path(self, symbol: str, target_date: date) -> Path:
        return (
            self.storage_dir
            / f"trades_{symbol}_{target_date.strftime('%Y-%m-%d')}.empty"
        )

    def _download_daily_data(self, api_client: API, symbol: str, target_date: date):
        print(f"Baixando dado para {target_date}")

        start_time = pd.Timestamp(target_date).isoformat(timespec="seconds")
        end_time = (
            pd.Timestamp(target_date) + timedelta(days=1, microseconds=1)
        ).isoformat(timespec="seconds")

        api_client.payload.update(
            {
                "start_time": start_time,
                "end_time": end_time,
                "page": 1,
                "page_size": 200,
            }
        )

        daily_records = []

        for trade in api_client.get_data_generator():
            daily_records.append(trade)

        if not daily_records:
            print(f"Nenhum trade encontrado para {target_date}")
            self._get_empty_marker_path(symbol, target_date).touch()
            return

        df_daily = pd.DataFrame(daily_records)

        df_daily["price"] = df_daily["price"].astype(float)
        df_daily["volume"] = df_daily["volume"].astype(float)
      

        df_daily.to_parquet(self._get_file_path(symbol, target_date), index=False)
        print(f"Salvo {len(df_daily)} registros")

    def _load_data_range(self, symbol: str, dates: list[date]) -> pd.DataFrame:
        files_to_read = [
            self._get_file_path(symbol=symbol, target_date=d)
            for d in dates
            if self._get_file_path(symbol, d).exists()
        ]

        if not files_to_read:
            return pd.DataFrame()

        df = pd.concat([pd.read_parquet(f) for f in files_to_read], ignore_index=True)
        return df

"""Exchange = Foxbit
Args:
    symbol = "string"
    start_date = "string"
    end_date = "string"
# TODO(HSPADIM):
# - Validar symbol: fazer o download de todos os simbolos da bolsa, salvar em
#   uma base de dados local (SQLite3), e verificar se os dados do cliente batem
#   com os dados da base de dados de simbolos
# - Validar start_date: verificar se o dado é um ISO
# - Validar end_date: verificar se o dado é um ISO
# - Validacao cruzada: verificar se start_date <= end_data

# Data Processing (Data Lake/Data Warehouse)
## ETL (raw data)
----------------
Args
 -> data loader
 -> parse data
 -> save data base
----------------

## ETL (process raw data)
----------------
 -> read data
 ...
----------------


"""

import logging
from logging.handlers import TimedRotatingFileHandler

import settings
from events.event_raw_data import EventRawData
from handlers.handle_raw_data import HandleRawData
from utils.get_args import get_args


def _setup_logging() -> None:
    """Debug-only logging, one file per day rotated at midnight."""
    settings.LOGS_DIR.mkdir(parents=True, exist_ok=True)
    handler = TimedRotatingFileHandler(
        settings.LOGS_DIR / "backtest.log",
        when="midnight",
        encoding="utf-8",
        utc=True,
    )
    logging.basicConfig(
        level=logging.DEBUG,
        handlers=[handler],
        format="%(asctime)s %(levelname)-8s %(name)s %(message)s",
    )


def main() -> None:
    _setup_logging()
    args = get_args()

    event_raw_data = EventRawData(
        symbol=args.symbol,
        start_date=args.start_date,
        end_date=args.end_date,
    )
    settings.DATABASE_DIR.mkdir(parents=True, exist_ok=True)
    handle_raw_data = HandleRawData(database_uri=settings.DATABASE_URI)
    _ = handle_raw_data.handle(event_raw_data)

    return


if __name__ == "__main__":
    main()

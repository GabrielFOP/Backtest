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
import sys

from configs.configs import DATABASE_DIR, DATABASE_URI
from events.event_raw_data import EventRawData
from handlers.handle_raw_data import HandleRawData
from utils.exit_code import EXIT_CODES
from utils.get_args import get_args
from utils.logging_config import _setup_logging


def main() -> int:
    _setup_logging()
    logger = logging.getLogger(__name__)

    try:
        args = get_args()

        event_raw_data = EventRawData(
            symbol=args.symbol,
            start_date=args.start_date,
            end_date=args.end_date,
        )
        DATABASE_DIR.mkdir(parents=True, exist_ok=True)
        handle_raw_data = HandleRawData(database_uri=DATABASE_URI)
        _ = handle_raw_data.handle(event_raw_data)
    except KeyboardInterrupt:
        logger.warning("Interrupted by user (Ctrl+C)")
        return EXIT_CODES.INTERRUPTED
    except Exception:
        logger.exception("Unhandled error")
        return EXIT_CODES.ERROR

    return EXIT_CODES.SUCCESS


if __name__ == "__main__":
    sys.exit(main())

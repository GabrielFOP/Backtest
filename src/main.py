"""Exchange = Foxbit
Args:
    symbol = "string"
    start_date = "string"
    end_date = "string"
# TODO(HSPADIM):
# - Validar symbol: fazer o download de todos os simbolos da bolsa, salvar em uma base de dados local (SQLite3), e verificar se os dados do cliente batem com os dados da base de dados de simbolos
# - Validar start_date: verificar se o dado é um ISO
# - Validar end_date: verificar se o dado é um ISO
# - Validacao cruzada: verificar se start_date <= end_data

# Data Processing (Data Lake/Data Warehouse)
## ETL (raw data)
----------------
Args
 -> data loader
 -> save data base
----------------

## ETL (process raw data)
----------------
 -> read data
 ...
----------------


"""

from utils.get_args import get_args
from events.event_raw_data import EventRawData
from handlers.handle_raw_data import HandleRawData

def main() -> None:
    args = get_args()

    event_raw_data = EventRawData(
        symbol=args.symbol,
        start_date=args.start_date,
        end_date=args.end_date,
    )
    handle_raw_data = HandleRawData()
    _ = handle_raw_data.handle(event_raw_data)

    return


if __name__ == "__main__":
    main()

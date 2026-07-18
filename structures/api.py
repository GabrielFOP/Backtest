from typing import Any, Dict
from dataclasses import dataclass
import requests
import time
from typing_extensions import Iterator
from utils.api_exceptions import ApiError

@dataclass(slots= True)    
class API: 
    name: str
    url: str
    path: str
    payload: dict[str,Any] 

    def get_data_generator(self) -> Iterator[Dict[str, Any]]:
        
        url = self.url + self.path

        with requests.Session() as session:
            
            while True:
                
                try: 
                    response = session.get(url, params=self.payload, timeout=10)
                    response.raise_for_status()

                    json_response = response.json()

                    trades_list = json_response.get("data", [])
                    
                    if not trades_list:
                        break

                    yield from trades_list

                    current_page = self.payload.get('page',1)
                    print(f"Baixada página {current_page} com {len(trades_list)} trades...")
                    
                    self.payload['page'] = self.payload.get('page', 1) + 1

                    time.sleep(0.45)

                    
                except requests.exceptions.HTTPError as http_err:
                   if http_err.response is not None:
                    status = http_err.response.status_code

                    if status == 429:
                        retry_after = int(http_err.response.headers.get("Retry-After", 5))
                        print(f"\n[{self.name}] Rate limit (429) na página {self.payload.get('page')}. Pausa de {retry_after}s...")
                        time.sleep(retry_after)
                        continue
                                                
                    raise ApiError(
                        message=f"Falha na requisição HTTP: {http_err}",
                        status_code=status,
                        api_name=self.name
                    ) from http_err
        
                except requests.exceptions.ConnectionError as conn_err:
                    raise ApiError(
                        message="Servidor fora do ar ou URL inválida.",
                        api_name=self.name
                    ) from conn_err
        
                except requests.exceptions.Timeout as timeout_err:
                    raise ApiError(
                        message="Tempo limite esgotado ao aguardar resposta.",
                        api_name=self.name
                    ) from timeout_err
        
                except requests.exceptions.RequestException as req_err:
                    raise ApiError(
                        message=f"Erro de rede genérico: {req_err}",
                        api_name=self.name
                    ) from req_err
        
                except ValueError as json_err:
                    raise ApiError(
                        message="A API não retornou um JSON válido.",
                        api_name=self.name
                    ) from json_err
        

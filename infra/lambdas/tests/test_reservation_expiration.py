import io
import json
from unittest.mock import MagicMock, patch

from conftest import load_lambda


def test_expires_reservation_with_correlation_id():
    mod = load_lambda("reservation_expiration")
    event = {
        "Records": [
            {
                "body": json.dumps(
                    {
                        "detail": {
                            "eventType": "VehicleReserved",
                            "correlationId": "corr-exp-1",
                            "payload": {"reservationId": "res-42"},
                        }
                    }
                )
            }
        ]
    }
    resp_ctx = MagicMock()
    resp_ctx.__enter__.return_value = io.BytesIO(b'{"result": "EXPIRED"}')

    with patch("urllib.request.urlopen", return_value=resp_ctx) as mock_open:
        result = mod.handler(event, None)

    assert result == {"statusCode": 200}
    req = mock_open.call_args.args[0]
    assert req.full_url.endswith("/internal/reservations/res-42/expire")
    assert req.get_header("X-correlation-id") == "corr-exp-1"

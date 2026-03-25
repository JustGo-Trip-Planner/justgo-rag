import json
import requests
from utils.payload_generator import generate_payload, generate_all_cases

API_URL = "http://127.0.0.1:8000/api/plan/generate"


def test_one_case():
    payload = generate_payload()
    print("Sending payload:")
    print(json.dumps(payload, ensure_ascii=False, indent=2))

    response = requests.post(API_URL, json=payload)

    print("\nStatus Code:", response.status_code)
    try:
        print(json.dumps(response.json(), ensure_ascii=False, indent=2))
    except Exception:
        print(response.text)


def test_all_cases():
    payloads = generate_all_cases()

    for i, payload in enumerate(payloads, start=1):
        print(f"\n===== CASE {i} =====")
        print(json.dumps(payload, ensure_ascii=False, indent=2))

        response = requests.post(API_URL, json=payload)

        print("Status Code:", response.status_code)
        try:
            print(json.dumps(response.json(), ensure_ascii=False, indent=2))
        except Exception:
            print(response.text)


if __name__ == "__main__":
    test_all_cases()
    # test_all_cases()
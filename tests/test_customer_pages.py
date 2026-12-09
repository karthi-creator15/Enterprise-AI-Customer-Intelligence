from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
HEADERS = {'x-api-key': 'test-key'}
CUSTOMER = {
    'age': 35, 'region': 'South', 'plan': 'Pro', 'tenure_months': 18,
    'monthly_spend': 1200, 'support_calls': 2, 'signup_date': '2024-01-15'
}

def test_customer_overview():
    response = client.get('/customer/overview', headers=HEADERS)
    assert response.status_code == 200
    assert response.json()['customers'] > 0
    assert 'model_metrics' in response.json()

def test_customer_prediction_endpoints():
    for endpoint in ('/predict/churn', '/predict/revenue', '/predict/segment'):
        response = client.post(endpoint, json={'customer': CUSTOMER}, headers=HEADERS)
        assert response.status_code == 200

def test_data_overview_and_eda_chart():
    response = client.get('/data/overview', headers=HEADERS)
    assert response.status_code == 200
    assert response.json()['table_count'] >= 3
    chart = client.get('/eda/01_line.png')
    assert chart.status_code == 200
    assert chart.headers['content-type'].startswith('image/png')

import pytest
from app import app

@pytest.fixture
def client():
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client

def test_health_check(client):
    """Test the health check endpoint."""
    rv = client.get('/health')
    assert rv.status_code == 200
    assert b'healthy' in rv.data

def test_home_page_load(client):
    """Test if the home page loads (it might show errors if AWS is not connected, but should return 200)."""
    rv = client.get('/')
    assert rv.status_code == 200
    assert b'AWS Cloud Dashboard' in rv.data

def test_sqs_endpoint_no_data(client):
    """Test SQS endpoint without data."""
    rv = client.post('/send-task', data={})
    assert rv.status_code == 302  # Expect redirect back to home

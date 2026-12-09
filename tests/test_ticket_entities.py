from app.ml.tickets import entities

def test_entities_extracts_contact_date_money_and_explicit_name():
    result = entities('My name is Alex Morgan. Email alex@example.com. Call 9876543210 on 12/10/2026. Refund ₹1,250.00')
    assert result['emails'] == ['alex@example.com']
    assert result['dates'] == ['12/10/2026']
    assert result['money'] == ['₹1,250.00']
    assert 'Alex Morgan' in result['names']

def test_streaming_redactor_catches_pii_split_across_chunks():
    from app.security import StreamingPIIRedactor
    redactor = StreamingPIIRedactor(holdback=32)
    first = redactor.feed('Customer email: alex@exa')
    second = redactor.feed('mple.com and phone 9876543210. ' + ('safe text ' * 8))
    final = redactor.feed('', final=True)
    combined = first + second + final
    assert 'alex@example.com' not in combined
    assert '9876543210' not in combined
    assert '[REDACTED]' in combined

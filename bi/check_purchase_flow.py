"""Følg en ny genbestilling på en frisk prøvedatabase via appen og Metabase."""

import json
import os
import re
from html.parser import HTMLParser
from http.client import HTTPConnection
from urllib.parse import quote, urldefrag, urlencode

from setup_metabase import DASHBOARD, Metabase, existing


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.links = []
        self.hidden = {}
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'a' and attrs.get('href'):
            self.links.append(attrs['href'])
        if tag == 'input' and attrs.get('type') == 'hidden':
            self.hidden[attrs['name']] = attrs['value']


def warehouse(path, form=None):
    # Koden bliver i det lokale Compose-netværk. Følg kun en formulars lokale kvitteringsside.
    assert path.startswith('/') and not path.startswith('//'), 'Appen pegede uden for demoen.'
    connection = HTTPConnection('web', 8000, timeout=30)
    headers = {'Host': 'localhost'}
    try:
        if form is None:
            connection.request('GET', path, headers=headers)
        else:
            headers.update({'Content-Type': 'application/x-www-form-urlencoded', 'Origin': 'http://localhost'})
            connection.request('POST', path, urlencode(form), headers)
        response = connection.getresponse()
        if form is not None:
            assert response.status == 303, f'Appen kvitterede ikke for {path} (HTTP {response.status}).'
            successor = response.getheader('Location')
        else:
            assert response.status == 200, f'Appen kunne ikke åbne {path} (HTTP {response.status}).'
            return response.read().decode()
    finally:
        connection.close()
    return warehouse(urldefrag(successor).url)


def receive(order_path, boxes, lot):
    receipt_id = Page(warehouse(order_path)).hidden['receipt_id']
    warehouse(order_path + '/receipts', {'receipt_id': receipt_id, 'lot': lot, 'quantity': boxes})


def report_cards(buyer):
    matches = buyer.call('GET', 'search?models=dashboard&q=' + quote(DASHBOARD))['data']
    dashboard = existing(matches, 'name', DASHBOARD)
    assert dashboard, 'Indkøberen kunne ikke finde sin oversigt.'
    path = f"dashboard/{dashboard['id']}"
    return {item['card']['name']: f"{path}/dashcard/{item['id']}/card/{item['card']['id']}/query"
            for item in buyer.call('GET', path)['dashcards']}


def order_on_card(buyer, query, order_id):
    result = buyer.call('POST', query, {'parameters': []})
    assert result['status'] == 'completed', 'Metabase kunne ikke hente leveringerne.'
    columns = [column['name'] for column in result['data']['cols']]
    rows = [dict(zip(columns, values, strict=True)) for values in result['data']['rows']]
    return existing(rows, 'Ordre', order_id)


def main():
    start = Page(warehouse('/indkoeb'))
    assert not any(re.fullmatch(r'/orders/PO-G\d+', link) for link in start.links), 'Brug en frisk prøvedatabase.'
    password = os.environ['MBFOOD_BUYER_PASSWORD']
    result = Page(warehouse('/indkoeb/bestil', {
        'request_id': start.hidden['request_id'], 'buyer_code': password, 'scenario': 'normal',
    }))
    orders = {link for link in result.links if re.fullmatch(r'/orders/PO-G\d+', link)}
    assert len(orders) == 1, 'Indkøberen skal få et link til én ny ordre hos testleverandøren.'
    order_path = orders.pop()
    order_id = order_path.rsplit('/', 1)[1]
    order = json.loads(warehouse('/api' + order_path))
    boxes = order['ordered']
    assert order['order_id'] == order_id and order['remaining'] == boxes and boxes > 2

    receive(order_path, boxes - 2, 'DEMO-FISK-A')
    buyer = Metabase()
    buyer.login_buyer(password)
    try:
        cards = report_cards(buyer)
        all_orders = cards['Alle ordrer og modtagelser']
        follow_up = cards['Disse ordrer kræver opfølgning']
        partial = order_on_card(buyer, all_orders, order_id)
        assert partial, f'Indkøberen mangler {order_id} i den samlede oversigt.'
        assert (partial['Bestilt'], partial['Modtaget'], partial['Mangler']) == (boxes, boxes - 2, 2)
        assert partial['Status'] == 'Delvist modtaget' and partial['Leverandør'] == 'Testleverandøren'
        assert partial['Aftalt levering'] and partial['Senest registreret'] and partial['Fuldt modtaget'] is None
        assert order_on_card(buyer, follow_up, order_id) is None, 'Den aftalte frist ligger stadig foran os.'

        receive(order_path, 2, 'DEMO-FISK-B')
        complete = order_on_card(buyer, all_orders, order_id)
        assert complete and (complete['Modtaget'], complete['Mangler']) == (boxes, 0)
        assert complete['Status'] == 'Leveret til tiden' and complete['Fuldt modtaget']
        assert complete['Aftalt levering'] == partial['Aftalt levering']
        assert order_on_card(buyer, follow_up, order_id) is None
    finally:
        buyer.call('DELETE', 'session')
    print(f'{order_id}: {boxes} kasser bestilt. Metabase viste først 2 i rest og derpå fuld levering.')


if __name__ == '__main__':
    main()

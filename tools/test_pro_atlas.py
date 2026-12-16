"""Offline browser regression. Requires Python Playwright and Chromium."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
with sync_playwright() as p:
    browser = p.chromium.launch(args=['--no-sandbox'])
    page = browser.new_page(viewport={'width': 1440, 'height': 1000})
    errors, requests = [], []
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.on('request', lambda req: requests.append(req.url))
    page.goto((ROOT/'docs/pro-atlas.html').as_uri())
    page.wait_for_function('document.querySelectorAll("#pick button").length === 7')
    page.get_by_role('button', name='雷达', exact=True).click()
    assert '206.0' in page.inner_text('#info')
    page.get_by_role('button', name='相机', exact=True).click()
    assert '173.8' in page.inner_text('#info')
    page.get_by_role('button', name='相对基座').click()
    assert '163.8' in page.inner_text('#info')
    for name in ['scan','vision','hull','explode']:
        page.locator('#'+name).check()
    for name in ['右侧','前视','顶视','斜看']:
        page.get_by_role('button', name=name, exact=True).click()
    page.locator('#dist').fill('107')
    assert '1.07' in page.inner_text('#distance')
    with page.expect_download() as d:
        page.locator('#json').click()
    model = json.loads(Path(d.value.path()).read_text())
    assert model['geometry']['camera']['center_z'] == .1738
    assert len(model['links']['camera_link']['parts']) == 14
    with page.expect_download() as d:
        page.locator('#csv').click()
    assert 'camera_link,43.700,17.500,173.800' in Path(d.value.path()).read_text()
    page.set_viewport_size({'width':390,'height':844})
    page.wait_for_timeout(100)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert not errors, errors
    assert not any(u.startswith(('https://','http://')) for u in requests), requests
    browser.close()
print('PASS offline atlas, all views, layer switches, coordinate reference, CSV/JSON and mobile')

"""Rebuild the dashboard table from UCI. Pass an existing ZIP to work offline."""
from pathlib import Path
from io import BytesIO
from urllib.request import urlopen
from zipfile import ZipFile
import sys
import pandas as pd
import numpy as np

URL = 'https://archive.ics.uci.edu/static/public/352/online+retail.zip'
records = 541909

def bands(values, edges, labels):
    # The left edge belongs to the new band.
    return pd.cut(values, [-np.inf, *edges, np.inf], labels=labels, right=False)

def transform(z):
    df = pd.read_excel(BytesIO(z.read('Online Retail.xlsx')))
    # Use twelve full months. The final December only covers nine days.
    lines = df[(df.InvoiceDate < '2011-12-01') & (df.UnitPrice>0) & (df.Quantity!=0)].copy()
    keys = ['Month','Country','Market','Price','Flow']
    count = 'Lines'
    value = (lines.Quantity*lines.UnitPrice).round(2)
    data = pd.DataFrame({
        'Month':lines.InvoiceDate.dt.strftime('%b %y'),
        'Country':lines.Country.replace({'EIRE':'Ireland','United Kingdom':'UK','United States':'USA'}),
        'Market':np.where(lines.Country.eq('United Kingdom'),'Domestic','International'),
        'Price':bands(lines.UnitPrice,[1,2,5,10,25],['<£1','£1 to <2','£2 to <5','£5 to <10','£10 to <25','£25+']),
        'Flow':np.where(value.lt(0),'Credit','Sale'),
        'Lines':1,'Gross':value.clip(lower=0),'Credits':-value.clip(upper=0),
        'Net':value,'Credit lines':value.lt(0).astype(int),'Units':lines.Quantity
    })
    assert len(df) == records, 'Unexpected source size. Check the UCI version.'
    assert data.notna().all().all(), 'Review missing or unmatched categories.'
    grouped = data.groupby(keys, observed=True, as_index=False, sort=True).sum()
    assert grouped[count].sum() == len(data)
    return grouped.round(6)

if __name__ == '__main__':
    src = Path(sys.argv[1]).read_bytes() if len(sys.argv) > 1 else urlopen(URL, timeout=120).read()
    with ZipFile(BytesIO(src)) as archive:
        out = transform(archive)
    out.to_csv(Path(__file__).parent / 'data.csv', index=False, lineterminator='\n')
    print(f'Wrote {len(out):,} groups')

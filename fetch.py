"""공공데이터포털에서 자료를 work/에 받는다. 다운로드 단추와 같은 순서를 따르며 가입이 필요 없다."""
import concurrent.futures as cf
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

WORK = Path(__file__).parent / 'work'
S = 'https://www.data.go.kr'


def get(u, data=None):
    return urllib.request.urlopen(urllib.request.Request(u, data, headers={'User-Agent': 'Mozilla/5.0', 'Referer': S + '/'}), timeout=90).read()


def save(pid, pk, path):
    j = json.loads(get(f'{S}/tcs/dss/selectFileDataDownload.do?' + urllib.parse.urlencode({'publicDataPk': pid, 'publicDataDetailPk': pk})))
    q = {'atchFileId': j['atchFileId'], 'fileDetailSn': j['fileDetailSn'], 'dataNm': j['dataSetFileDetailInfo']['dataNm']}
    path.write_bytes(get(f'{S}/cmm/cmm/fileDownload.do?' + urllib.parse.urlencode(q)))
    return path.name, q['dataNm']


def jobs():
    paths = json.loads(get('https://infuser.odcloud.kr/oas/docs?namespace=3073222/v1'))['paths']
    for k, v in paths.items():  # 공공하수처리시설 현황, 해마다 한 파일
        yield '3073222', k.split('/')[-1], WORK / 'years' / (re.search(r'_(\d{4})\d{4}$', v['get']['summary'])[1] + '.raw')
    for pid in ('15088167', '15094255', '15146054'):  # 대구, 구미의 일별 수질, 환경기초시설의 좌표
        page = get(f'{S}/data/{pid}/fileData.do').decode('utf-8', 'ignore')
        yield pid, re.search(r'publicDataDetailPk" value="([^"]+)', page)[1], WORK / f'{pid}.raw'


if __name__ == '__main__':
    (WORK / 'years').mkdir(parents=True, exist_ok=True)
    with cf.ThreadPoolExecutor(3) as ex:
        for r in ex.map(lambda j: save(*j), jobs()):
            print(*r)
    # 서울시 물재생센터 수질현황(OA-15562): 열린데이터광장의 CSV 단추와 같다
    q = {'srvType': 'S', 'infId': 'OA-15562', 'serviceKind': 1, 'pageNo': 1, 'gridTotalCnt': 1, 'ssUserId': 'SAMPLE_VIEW',
         'strWhere': '', 'strOrderby': '', 'filterCol': '필터선택', 'txtFilter': ''}
    (WORK / 'seoul.csv').write_bytes(get('https://datafile.seoul.go.kr/bigfile/iot/sheet/csv/download.do', urllib.parse.urlencode(q).encode()))

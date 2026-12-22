import sys,os,json,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import page_reader as p
url='https://jobs.example.com/jobs/analyst'
class Reader(unittest.TestCase):
 def test_public(self):
  raw='<html><meta property="og:site_name" content="Example"><h1>Analyst</h1><span itemprop="jobLocation">Chicago, IL</span><section id="job-description">'+('Use SQL for operations reporting. '*10)+'</section><form>excluded</form></html>'
  self.assertNotIn('excluded',p.extract(url,raw)['description'])
  with self.assertRaises(p.FetchError):p.extract(url,'<html><input type="password"></html>')
 @patch.dict(os.environ,FIRECRAWL_API_KEY='fixture',ASTRA_FIRECRAWL_HOSTS='jobs.example.com')
 @patch('network.addresses')
 @patch('http.client.HTTPSConnection')
 def test_cloud(self,http,dns):
  for suffix in ['?email=x','#contact','/apply','/login','/candidate','/application']:
   with self.assertRaises(p.FetchError):p.public_cloud(url+suffix)
  http.assert_not_called()
  r=http.return_value.getresponse.return_value;r.status=200
  data=dict(success=True,data=dict(html='<h1>Analyst</h1>',metadata=dict(url=url,statusCode=200)))
  r.read.return_value=json.dumps(data).encode()
  self.assertEqual(p.public_cloud(url),data['data']['html'])
  self.assertEqual(json.loads(http.return_value.request.call_args.args[2])['url'],url)
  data['data']['metadata']['url']='https://other.example.com/jobs/analyst'
  r.read.return_value=json.dumps(data).encode()
  with self.assertRaises(p.FetchError):p.public_cloud(url)
if __name__=='__main__':unittest.main()

# From the repository root, after building the local web image.
# Serve synthetic metadata on loopback only. No account or media writes.
$ErrorActionPreference = 'Stop'
$previousBase = $env:PLAYWRIGHT_BASE_URL
$previousFixture = $env:FEED_FIXTURE
$fixture=@'
const http = require("node:http");
let dropFirst = true;
http.createServer((req,res)=>{
 res.setHeader("Content-Type","application/json");
 if(!req.url.startsWith("/api/v1/videos/")){res.statusCode=404;res.end("{}");return;}
 if (dropFirst) { dropFirst = false; req.socket.destroy(); return; }
 res.end(JSON.stringify({next:"/api/v1/videos/?page=2",results:[1,2,3,4].map(i=>({id:String(i),title:"Test clip",display_name:"Person "+i,profile_slug:"person-"+i,profile_id:String(i),whatsapp:i===1?"https://wa.me/254700000000":null,city:"Coast",poster_id:null}))}));
}).listen(8000,"127.0.0.1",()=>require("./server.js"));
'@
$id=docker run --rm --pull never -d -p 127.0.0.1::3000 -e API_INTERNAL_URL=http://127.0.0.1:8000 cityescortfinder-web:local node -e $fixture
if ($id -notmatch '^[a-f0-9]{64}$') {throw 'fixture startup failed'}
try {
 $env:FEED_FIXTURE="1";$env:PLAYWRIGHT_BASE_URL='http://'+(docker port $id 3000/tcp)
 Start-Sleep 4
 Push-Location apps/web
 node node_modules/@playwright/test/cli.js test video-feed.spec.ts -g 'fixture feed' --output="$env:TEMP/cef8-play-fixture" --reporter=line
 $result=$LASTEXITCODE
 Pop-Location
} finally {
 $env:FEED_FIXTURE=$previousFixture
 $env:PLAYWRIGHT_BASE_URL=$previousBase
 docker stop -t 2 $id | Out-Null
}
if ($result) { throw 'Video feed test failed' }

# Run from the repository root. No application services, volumes or credentials.
$ErrorActionPreference = 'Stop'
$source = (Resolve-Path 'infrastructure/load').Path
$image = 'cityescortfinder-api:local'
$database = docker run --pull never --rm -d --network none --tmpfs /var/lib/postgresql/data -e POSTGRES_HOST_AUTH_METHOD=trust -e POSTGRES_DB=phase8_disposable postgres:17-alpine -c jit=off
if ($LASTEXITCODE -or $database -notmatch '^[a-f0-9]{64}$') { throw 'Database startup failed' }
try {
    for ($i=0; $i -lt 45; $i++) {
        docker exec $database pg_isready -h 127.0.0.1 -U postgres -d phase8_disposable
        if (!$LASTEXITCODE) { break }
        Start-Sleep -Seconds 1
    }
    if ($LASTEXITCODE) { throw 'Database not ready' }
    $commands = @'
python manage.py migrate --noinput --verbosity 0
python /load/directory.py seed
gunicorn config.wsgi:application --bind 127.0.0.1:8000 --workers 2 --threads 2 --no-control-socket &
pid=$!
trap "kill $pid" EXIT
sleep 3
python /load/directory.py 10000 12
'@
    docker run --pull never --rm --network "container:$database" `
        --mount "type=bind,source=$source,target=/load,readonly" `
        -e PYTHONPATH=/app -e APP_ENV=test -e DATABASE_URL=postgresql://postgres@127.0.0.1/phase8_disposable `
        $image sh -ec ($commands.Replace("`r",""))
    if ($LASTEXITCODE) { throw 'Directory load check failed' }
} finally {
    docker stop $database | Out-Null
}

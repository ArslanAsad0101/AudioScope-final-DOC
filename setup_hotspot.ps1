$wsl_ip = (wsl hostname -I).Trim()
Write-Host "WSL IP: $wsl_ip"

if (-not $wsl_ip) {
    Write-Error "Error: No WSL IP found."
    exit
}

# 1. Port Forwarding
netsh interface portproxy delete v4tov4 listenport=8000 listenaddress=0.0.0.0
netsh interface portproxy add v4tov4 listenport=8000 listenaddress=0.0.0.0 connectport=8000 connectaddress=$wsl_ip

# 2. Firewall
New-NetFirewallRule -DisplayName "AudioScope 8000" -Direction Inbound -LocalPort 8000 -Protocol TCP -Action Allow -Profile Any -ErrorAction SilentlyContinue | Out-Null

Write-Host "SUCCESS: Port 8000 is Open and Forwarded!"
Write-Host "You can now connect."

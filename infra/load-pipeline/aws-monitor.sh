#!/usr/bin/env bash
# Show the running hosted load in Grafana on this Mac: open the load task's exporter to this Mac's address only, and point
# the Mac's Prometheus at it. With no load task running, point it back at this Mac's exporter. The load never depends on
# this: run it or not, at any time.
#
#   infra/load-pipeline/aws-monitor.sh
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
export AWS_DEFAULT_REGION=us-east-1 AWS_PAGER=""
cluster=edgartools-prod-warehouse
name=edgartools-prod-load
port=9108
monitor() { (cd "$here/../.." && uv run --no-sync python skills/load-monitoring/scripts/monitoring.py target "$@"); }

task="$(aws ecs list-tasks --cluster "$cluster" --family "$name" --query 'taskArns[0]' --output text)"
if [ "$task" = None ]; then
  monitor
  echo "monitor: no load task is running: Grafana reads this Mac's exporter"
  exit 0
fi
mac="$(curl -fsS --max-time 20 https://checkip.amazonaws.com | tr -d '[:space:]')"
[[ "$mac" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "this Mac's public address could not be read" >&2; exit 2; }
group="$(aws ec2 describe-security-groups --filters "Name=group-name,Values=$name-metrics" --query 'SecurityGroups[0].GroupId' --output text)"
held="$(aws ec2 describe-security-groups --group-ids "$group" --query 'SecurityGroups[0].IpPermissions[].IpRanges[].CidrIp' --output text)"
open=""
for cidr in $held; do
  if [ "$cidr" = "$mac/32" ]; then open=yes
  else aws ec2 revoke-security-group-ingress --group-id "$group" --protocol tcp --port "$port" --cidr "$cidr" >/dev/null
  fi
done
[ -n "$open" ] || aws ec2 authorize-security-group-ingress --group-id "$group" --protocol tcp --port "$port" --cidr "$mac/32" >/dev/null
eni="$(aws ecs describe-tasks --cluster "$cluster" --tasks "$task" --query \
  'tasks[0].attachments[?type==`ElasticNetworkInterface`] | [0].details[?name==`networkInterfaceId`].value | [0]' --output text)"
address="$(aws ec2 describe-network-interfaces --network-interface-ids "$eni" --query 'NetworkInterfaces[0].Association.PublicIp' --output text)"
monitor "$address:$port"
echo "monitor: Grafana on this Mac reads the load task's exporter (http://127.0.0.1:3001)"

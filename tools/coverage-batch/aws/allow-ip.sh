#!/bin/sh
# Opens SSH to the machine of the batch for the current public address of this machine, and closes
# it for every other address. Runs on the local machine when the address changed (ssh tcc-aws then
# times out, while the machine keeps running: the runs inside tmux are not affected).
#
#     aws/allow-ip.sh
set -eu
region=${TCC_AWS_REGION:-us-east-2}
name=tcc-c18-coverage
ec2() { aws --region "$region" --output text ec2 "$@"; }

group=$(ec2 describe-security-groups --filters "Name=group-name,Values=$name" --query 'SecurityGroups[0].GroupId')
address="$(curl -fsS https://checkip.amazonaws.com)/32"
for cidr in $(ec2 describe-security-groups --group-ids "$group" --query 'SecurityGroups[0].IpPermissions[?FromPort==`22`].IpRanges[].CidrIp'); do
    [ "$cidr" = "$address" ] || ec2 revoke-security-group-ingress --group-id "$group" --protocol tcp --port 22 --cidr "$cidr" >/dev/null
done
if ! output=$(ec2 authorize-security-group-ingress --group-id "$group" --protocol tcp --port 22 --cidr "$address" 2>&1); then
    case $output in
        *Duplicate*) ;;
        *) echo "$output"; exit 1 ;;
    esac
fi
echo "SSH open for $address only"

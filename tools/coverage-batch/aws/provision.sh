#!/bin/sh
# Creates the EC2 machine of the coverage runs that need more memory than the batch machine, and an
# SSH alias (tcc-aws) to reach it. Runs on the local machine, after `aws login`.
#
#     aws/provision.sh
#
# Optional environment: TCC_AWS_REGION (us-east-2, the only region the account allows), TCC_AWS_INSTANCE_TYPE (m7i.4xlarge),
# TCC_AWS_VOLUME_GB (150). The machine is Ubuntu 24.04 (the release of the batch machine), on demand,
# with a gp3 root volume that is deleted with it. Only SSH is open, and only to the current public
# address of this machine. Stops without creating anything when a machine of the batch already
# exists or when the vCPU quota of the account is too small. aws/teardown.sh removes everything.
set -eu
region=${TCC_AWS_REGION:-us-east-2}
type=${TCC_AWS_INSTANCE_TYPE:-m7i.4xlarge}
volume=${TCC_AWS_VOLUME_GB:-150}
name=tcc-c18-coverage
key="$HOME/.ssh/tcc-c18-aws"
known_hosts="$HOME/.ssh/known_hosts.tcc-aws"
ec2() { aws --region "$region" --output text ec2 "$@"; }

account=$(aws --output text sts get-caller-identity --query Account)
echo "account $account, region $region, type $type, volume ${volume} GB"

existing=$(ec2 describe-instances \
    --filters "Name=tag:Name,Values=$name" "Name=instance-state-name,Values=pending,running,stopping,stopped" \
    --query 'Reservations[].Instances[].InstanceId')
if [ -n "$existing" ]; then
    echo "a machine of the batch already exists: $existing (aws/teardown.sh removes it)"
    exit 3
fi

vcpus=$(ec2 describe-instance-types --instance-types "$type" --query 'InstanceTypes[0].VCpuInfo.DefaultVCpus')
quota=$(aws --region "$region" --output text service-quotas get-service-quota \
    --service-code ec2 --quota-code L-1216C47A --query 'Quota.Value')
quota=${quota%.*}
echo "vCPUs of $type: $vcpus; on-demand standard vCPU quota: $quota"
if [ "$quota" -lt "$vcpus" ]; then
    echo "the quota is below $vcpus vCPUs: request an increase of L-1216C47A in Service Quotas first"
    exit 3
fi

install -d -m 700 "$HOME/.ssh"
[ -f "$key" ] || ssh-keygen -q -t ed25519 -N "" -C tcc-c18-aws -f "$key"
if ! ec2 describe-key-pairs --key-names "$name" >/dev/null 2>&1; then
    ec2 import-key-pair --key-name "$name" --public-key-material "fileb://$key.pub" >/dev/null
fi

vpc=$(ec2 describe-vpcs --filters Name=is-default,Values=true --query 'Vpcs[0].VpcId')
if [ "$vpc" = "None" ]; then
    echo "the region has no default VPC"
    exit 3
fi
group=$(ec2 describe-security-groups --filters "Name=group-name,Values=$name" "Name=vpc-id,Values=$vpc" \
    --query 'SecurityGroups[0].GroupId')
if [ "$group" = "None" ]; then
    group=$(ec2 create-security-group --group-name "$name" --vpc-id "$vpc" \
        --description "SSH to the coverage machine of TCC-C18" --query GroupId)
fi
address=$(curl -fsS https://checkip.amazonaws.com)
if ! output=$(ec2 authorize-security-group-ingress --group-id "$group" --protocol tcp --port 22 \
        --cidr "$address/32" 2>&1); then
    case $output in
        *Duplicate*) ;;
        *) echo "$output"; exit 1 ;;
    esac
fi

image=$(aws --region "$region" --output text ssm get-parameter \
    --name /aws/service/canonical/ubuntu/server/24.04/stable/current/amd64/hvm/ebs-gp3/ami-id \
    --query Parameter.Value)
root_device=$(ec2 describe-images --image-ids "$image" --query 'Images[0].RootDeviceName')
echo "image $image ($root_device)"

instance=$(ec2 run-instances --image-id "$image" --instance-type "$type" --key-name "$name" \
    --security-group-ids "$group" \
    --block-device-mappings "DeviceName=$root_device,Ebs={VolumeSize=$volume,VolumeType=gp3,DeleteOnTermination=true}" \
    --metadata-options HttpTokens=required,HttpEndpoint=enabled \
    --tag-specifications \
        "ResourceType=instance,Tags=[{Key=Name,Value=$name},{Key=project,Value=tcc-c18}]" \
        "ResourceType=volume,Tags=[{Key=Name,Value=$name},{Key=project,Value=tcc-c18}]" \
    --query 'Instances[0].InstanceId')
echo "instance $instance: waiting until it runs"
ec2 wait instance-running --instance-ids "$instance"
ip=$(ec2 describe-instances --instance-ids "$instance" --query 'Reservations[0].Instances[0].PublicIpAddress')
if [ "$ip" = "None" ]; then
    echo "the machine $instance has no public address (subnet without auto-assign); it is billed: run aws/teardown.sh"
    exit 1
fi

config="$HOME/.ssh/config"
touch "$config"
chmod 600 "$config"
awk '/^# tcc-aws start$/ {skip = 1} !skip {print} /^# tcc-aws end$/ {skip = 0}' "$config" > "$config.tmp"
cat >> "$config.tmp" <<EOF
# tcc-aws start
Host tcc-aws
    HostName $ip
    User ubuntu
    IdentityFile $key
    IdentitiesOnly yes
    StrictHostKeyChecking accept-new
    UserKnownHostsFile $known_hosts
    ServerAliveInterval 60
# tcc-aws end
EOF
mv "$config.tmp" "$config"
rm -f "$known_hosts"

tries=0
until ssh -o ConnectTimeout=5 -o BatchMode=yes tcc-aws true 2>/dev/null; do
    tries=$((tries + 1))
    if [ "$tries" -ge 60 ]; then
        echo "no SSH answer after 5 minutes; the machine is running and billed: check it or run aws/teardown.sh"
        exit 1
    fi
    sleep 5
done
echo "ready: ssh tcc-aws ($instance, $ip, $type in $region). The machine is billed until aws/teardown.sh."

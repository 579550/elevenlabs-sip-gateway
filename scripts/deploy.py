#!/usr/bin/env python3
"""
ElevenLabs SIP Gateway Deployment Script

Deploys FreeSWITCH on EC2 with Chime Voice Connector, pre-configured for ElevenLabs.
Outputs SIP trunk credentials ready to paste into ElevenLabs dashboard.

Usage:
    python deploy.py --region us-west-2 --name my-gateway --key-name my-ssh-key
"""

import argparse
import json
import secrets
import subprocess
import sys
import time
from typing import Optional, Tuple

def run_aws(cmd: list, capture: bool = True) -> Optional[str]:
    """Run AWS CLI command and return output."""
    try:
        result = subprocess.run(
            ["aws"] + cmd,
            capture_output=capture,
            text=True,
            check=True
        )
        return result.stdout.strip() if capture else None
    except subprocess.CalledProcessError as e:
        print(f"Error: {e.stderr}")
        return None

def run_ssh(ip: str, key_path: str, command: str) -> bool:
    """Run command on EC2 via SSH."""
    ssh_cmd = [
        "ssh", "-o", "StrictHostKeyChecking=no",
        "-o", "UserKnownHostsFile=/dev/null",
        "-o", "LogLevel=ERROR",
        "-i", key_path,
        f"ubuntu@{ip}",
        command
    ]
    try:
        subprocess.run(ssh_cmd, check=True, capture_output=True, text=True)
        return True
    except subprocess.CalledProcessError as e:
        print(f"SSH Error: {e.stderr}")
        return False

def find_vpc_and_subnet(region: str) -> Tuple[str, str]:
    """Find a VPC and public subnet."""
    print("Finding VPC and subnet...")
    
    # Try default VPC first
    result = run_aws([
        "ec2", "describe-vpcs",
        "--filters", "Name=is-default,Values=true",
        "--query", "Vpcs[0].VpcId",
        "--output", "text",
        "--region", region
    ])
    
    if result and result != "None":
        vpc_id = result
    else:
        # Find any VPC
        result = run_aws([
            "ec2", "describe-vpcs",
            "--query", "Vpcs[0].VpcId",
            "--output", "text",
            "--region", region
        ])
        if not result or result == "None":
            print("ERROR: No VPC found. Please create a VPC first.")
            sys.exit(1)
        vpc_id = result
    
    # Find public subnet
    result = run_aws([
        "ec2", "describe-subnets",
        "--filters", f"Name=vpc-id,Values={vpc_id}",
        "--query", "Subnets[?MapPublicIpOnLaunch==`true`].SubnetId | [0]",
        "--output", "text",
        "--region", region
    ])
    
    if not result or result == "None":
        # Try any subnet
        result = run_aws([
            "ec2", "describe-subnets",
            "--filters", f"Name=vpc-id,Values={vpc_id}",
            "--query", "Subnets[0].SubnetId",
            "--output", "text",
            "--region", region
        ])
    
    if not result or result == "None":
        print("ERROR: No subnet found.")
        sys.exit(1)
    
    subnet_id = result
    print(f"  VPC: {vpc_id}, Subnet: {subnet_id}")
    return vpc_id, subnet_id

def create_security_group(name: str, region: str, vpc_id: str) -> str:
    """Create security group with SIP/RTP ports."""
    print(f"Creating security group: {name}-sg")
    
    sg_id = run_aws([
        "ec2", "create-security-group",
        "--group-name", f"{name}-sg",
        "--description", f"ElevenLabs SIP Gateway - {name}",
        "--vpc-id", vpc_id,
        "--region", region,
        "--query", "GroupId",
        "--output", "text"
    ])
    
    if not sg_id:
        print("ERROR: Failed to create security group")
        sys.exit(1)
    
    rules = [
        ("tcp", "22", "22"),       # SSH
        ("udp", "5060", "5060"),   # SIP UDP (Chime)
        ("tcp", "5060", "5060"),   # SIP TCP (ElevenLabs)
        ("tcp", "5061", "5061"),   # SIP TLS
        ("udp", "16384", "32767"), # RTP
    ]
    
    for proto, from_port, to_port in rules:
        run_aws([
            "ec2", "authorize-security-group-ingress",
            "--group-id", sg_id,
            "--protocol", proto,
            "--port", f"{from_port}" if from_port == to_port else f"{from_port}-{to_port}",
            "--cidr", "0.0.0.0/0",
            "--region", region
        ], capture=False)
    
    print(f"  Created: {sg_id}")
    return sg_id

def get_latest_ubuntu_ami(region: str) -> str:
    """Get latest Ubuntu 24.04 AMI."""
    print("Finding Ubuntu 24.04 AMI...")
    
    ami_id = run_aws([
        "ec2", "describe-images",
        "--owners", "099720109477",
        "--filters", "Name=name,Values=ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*",
        "--query", "sort_by(Images, &CreationDate)[-1].ImageId",
        "--output", "text",
        "--region", region
    ])
    
    if not ami_id:
        print("ERROR: Could not find Ubuntu AMI")
        sys.exit(1)
    
    print(f"  AMI: {ami_id}")
    return ami_id

def launch_instance(name: str, region: str, sg_id: str, subnet_id: str, 
                    ami_id: str, key_name: str, instance_type: str, storage_gb: int) -> Tuple[str, str]:
    """Launch EC2 instance."""
    print(f"Launching EC2 instance: {name}")
    
    instance_id = run_aws([
        "ec2", "run-instances",
        "--image-id", ami_id,
        "--instance-type", instance_type,
        "--key-name", key_name,
        "--security-group-ids", sg_id,
        "--subnet-id", subnet_id,
        "--associate-public-ip-address",
        "--block-device-mappings", json.dumps([{
            "DeviceName": "/dev/sda1",
            "Ebs": {"VolumeSize": storage_gb, "VolumeType": "gp3"}
        }]),
        "--tag-specifications", f"ResourceType=instance,Tags=[{{Key=Name,Value={name}}},{{Key=Project,Value=elevenlabs-sip-gateway}}]",
        "--region", region,
        "--query", "Instances[0].InstanceId",
        "--output", "text"
    ])
    
    if not instance_id:
        print("ERROR: Failed to launch instance")
        sys.exit(1)
    
    print(f"  Instance ID: {instance_id}")
    print("  Waiting for instance to be running...")
    
    run_aws([
        "ec2", "wait", "instance-running",
        "--instance-ids", instance_id,
        "--region", region
    ], capture=False)
    
    public_ip = run_aws([
        "ec2", "describe-instances",
        "--instance-ids", instance_id,
        "--region", region,
        "--query", "Reservations[0].Instances[0].PublicIpAddress",
        "--output", "text"
    ])
    
    print(f"  Public IP: {public_ip}")
    return instance_id, public_ip

def create_voice_connector(name: str, region: str, public_ip: str) -> str:
    """Create Chime Voice Connector with UDP origination."""
    print(f"Creating Chime Voice Connector: {name}")
    
    vc_id = run_aws([
        "chime-sdk-voice", "create-voice-connector",
        "--name", name,
        "--no-require-encryption",  # Important: avoids TLS issues
        "--aws-region", region,
        "--region", region,
        "--query", "VoiceConnector.VoiceConnectorId",
        "--output", "text"
    ])
    
    if not vc_id:
        print("ERROR: Failed to create voice connector")
        sys.exit(1)
    
    print(f"  Voice Connector ID: {vc_id}")
    
    # Configure origination (UDP for reliability)
    print("  Configuring origination (UDP)...")
    run_aws([
        "chime-sdk-voice", "put-voice-connector-origination",
        "--voice-connector-id", vc_id,
        "--region", region,
        "--origination", json.dumps({
            "Routes": [{
                "Host": public_ip,
                "Port": 5060,
                "Protocol": "UDP",
                "Priority": 1,
                "Weight": 1
            }],
            "Disabled": False
        })
    ], capture=False)
    
    # Configure termination
    print("  Configuring termination...")
    run_aws([
        "chime-sdk-voice", "put-voice-connector-termination",
        "--voice-connector-id", vc_id,
        "--region", region,
        "--termination", json.dumps({
            "CpsLimit": 1,
            "CallingRegions": ["US"],
            "CidrAllowedList": [f"{public_ip}/32"],
            "Disabled": False
        })
    ], capture=False)
    
    return vc_id

def provision_phone_number(region: str, vc_id: str, state: str = "WA") -> str:
    """Search, order, and associate a phone number."""
    print(f"Searching for phone numbers in {state}...")
    
    result = run_aws([
        "chime-sdk-voice", "search-available-phone-numbers",
        "--phone-number-type", "Local",
        "--state", state,
        "--max-results", "5",
        "--region", region
    ])
    
    if not result:
        print("ERROR: Could not search phone numbers")
        sys.exit(1)
    
    data = json.loads(result)
    numbers = data.get("E164PhoneNumbers", [])
    
    if not numbers:
        print(f"ERROR: No phone numbers available in {state}")
        sys.exit(1)
    
    phone_number = numbers[0]
    print(f"  Found: {phone_number}")
    
    # Order the number
    print("  Ordering phone number...")
    order_result = run_aws([
        "chime-sdk-voice", "create-phone-number-order",
        "--product-type", "VoiceConnector",
        "--e164-phone-numbers", phone_number,
        "--region", region
    ])
    
    if not order_result:
        print("ERROR: Failed to order phone number")
        sys.exit(1)
    
    # Wait for order to complete
    print("  Waiting for order to complete...")
    time.sleep(10)
    
    # Associate with voice connector
    print("  Associating with voice connector...")
    run_aws([
        "chime-sdk-voice", "associate-phone-numbers-with-voice-connector",
        "--voice-connector-id", vc_id,
        "--e164-phone-numbers", phone_number,
        "--region", region
    ], capture=False)
    
    print(f"  Phone number ready: {phone_number}")
    return phone_number

def install_freeswitch(ip: str, key_path: str, sip_password: str) -> bool:
    """Install and configure FreeSWITCH via SSH."""
    print("Installing FreeSWITCH on EC2...")
    print("  Waiting for SSH to be ready...")
    
    # Wait for SSH
    for _ in range(30):
        if run_ssh(ip, key_path, "echo ready"):
            break
        time.sleep(5)
    else:
        print("ERROR: SSH not available after 150 seconds")
        return False
    
    # Install Docker
    print("  Installing Docker...")
    commands = [
        "sudo apt-get update -qq",
        "sudo apt-get install -y -qq docker.io",
        "sudo systemctl enable docker",
        "sudo systemctl start docker",
        "sudo usermod -aG docker ubuntu",
    ]
    
    for cmd in commands:
        if not run_ssh(ip, key_path, cmd):
            print(f"ERROR: Failed to run: {cmd}")
            return False
    
    # Pull and run FreeSWITCH
    print("  Starting FreeSWITCH container...")
    run_ssh(ip, key_path, "sudo docker pull safarov/freeswitch:latest")
    run_ssh(ip, key_path, "sudo docker run -d --name freeswitch --network host --restart unless-stopped safarov/freeswitch:latest")
    
    time.sleep(5)
    
    # Create SIP profile with ElevenLabs gateway
    print("  Configuring FreeSWITCH for ElevenLabs...")
    
    sip_profile = f'''<profile name="internal">
  <aliases></aliases>
  <gateways>
    <gateway name="elevenlabs">
      <param name="username" value="elevenlabs-user"/>
      <param name="password" value="{sip_password}"/>
      <param name="proxy" value="sip.rtc.elevenlabs.io"/>
      <param name="register" value="false"/>
      <param name="caller-id-in-from" value="true"/>
      <param name="register-transport" value="tcp"/>
    </gateway>
  </gateways>
  <domains>
    <domain name="all" alias="true" parse="false"/>
  </domains>
  <settings>
    <param name="debug" value="0"/>
    <param name="sip-trace" value="no"/>
    <param name="context" value="public"/>
    <param name="dialplan" value="XML"/>
    <param name="sip-ip" value="$$${{local_ip_v4}}"/>
    <param name="sip-port" value="5060"/>
    <param name="ext-sip-ip" value="{ip}"/>
    <param name="rtp-ip" value="$$${{local_ip_v4}}"/>
    <param name="ext-rtp-ip" value="{ip}"/>
    <param name="rtp-timer-name" value="soft"/>
    <param name="inbound-codec-prefs" value="PCMU,PCMA"/>
    <param name="outbound-codec-prefs" value="PCMU,PCMA"/>
    <param name="inbound-late-negotiation" value="true"/>
    <param name="aggressive-nat-detection" value="true"/>
    <param name="apply-nat-acl" value="nat.auto"/>
    <param name="auth-calls" value="false"/>
    <param name="apply-inbound-acl" value="any_v4.auto"/>
    <param name="max-recv-rps" value="100"/>
    <param name="manage-presence" value="false"/>
    <param name="dtmf-type" value="rfc2833"/>
  </settings>
</profile>'''
    
    dialplan = '''<include>
  <extension name="route_to_elevenlabs">
    <condition field="destination_number" expression="^(.*)$">
      <action application="set" data="effective_caller_id_number=${caller_id_number}"/>
      <action application="set" data="effective_caller_id_name=${caller_id_name}"/>
      <action application="log" data="INFO Routing to ElevenLabs: ${destination_number}"/>
      <action application="bridge" data="{sip_transport=tcp}sofia/gateway/elevenlabs/${destination_number}"/>
    </condition>
  </extension>
</include>'''
    
    # Write configs (escape for shell)
    sip_profile_escaped = sip_profile.replace("'", "'\\''").replace("$$$", "$")
    dialplan_escaped = dialplan.replace("'", "'\\''")
    
    run_ssh(ip, key_path, f"echo '{sip_profile_escaped}' | sudo tee /tmp/internal.xml > /dev/null")
    run_ssh(ip, key_path, f"echo '{dialplan_escaped}' | sudo tee /tmp/elevenlabs.xml > /dev/null")
    
    run_ssh(ip, key_path, "sudo docker cp /tmp/internal.xml freeswitch:/etc/freeswitch/sip_profiles/internal.xml")
    run_ssh(ip, key_path, "sudo docker cp /tmp/elevenlabs.xml freeswitch:/etc/freeswitch/dialplan/public/01_elevenlabs.xml")
    
    # Restart FreeSWITCH
    print("  Restarting FreeSWITCH...")
    run_ssh(ip, key_path, "sudo docker restart freeswitch")
    
    time.sleep(5)
    print("  FreeSWITCH configured!")
    return True

def print_output(phone_number: str, public_ip: str, sip_password: str, 
                 vc_id: str, instance_id: str, region: str):
    """Print SIP trunk credentials for ElevenLabs."""
    
    print("\n" + "="*64)
    print("╔══════════════════════════════════════════════════════════════╗")
    print("║           ELEVENLABS SIP TRUNK CONFIGURATION                 ║")
    print("╠══════════════════════════════════════════════════════════════╣")
    print(f"║ Phone Number: {phone_number:<47} ║")
    print("║                                                              ║")
    print("║ OUTBOUND CONFIGURATION (paste in ElevenLabs dashboard):      ║")
    print(f"║   Address: {public_ip:<50} ║")
    print("║   Transport: TCP  ← IMPORTANT!                               ║")
    print("║   Media Encryption: Allowed                                  ║")
    print("║   Username: elevenlabs-user                                  ║")
    print(f"║   Password: {sip_password:<49} ║")
    print("║                                                              ║")
    print("║ INBOUND CONFIGURATION:                                       ║")
    print("║   Your calls route: PSTN → Chime → FreeSWITCH → ElevenLabs   ║")
    print("║   No additional config needed for inbound.                   ║")
    print("╚══════════════════════════════════════════════════════════════╝")
    print("="*64)
    
    print(f"""
AWS RESOURCES CREATED:
  - EC2 Instance: {instance_id}
  - Public IP: {public_ip}
  - Voice Connector: {vc_id}
  - Phone Number: {phone_number}
  - Region: {region}

NEXT STEPS:
  1. Go to ElevenLabs → Phone Numbers → Import SIP Trunk
  2. Enter the phone number and outbound config above
  3. Set Transport to TCP (important!)
  4. Assign an agent to handle calls
  5. Call {phone_number} to test!

⚠️  SECURITY WARNING:
    This is a POC deployment with open security groups.
    Lock down ports for production use.
""")

def main():
    parser = argparse.ArgumentParser(description="Deploy ElevenLabs SIP Gateway")
    parser.add_argument("--region", default="us-west-2", help="AWS region")
    parser.add_argument("--name", required=True, help="Name for resources")
    parser.add_argument("--key-name", required=True, help="EC2 key pair name")
    parser.add_argument("--key-path", help="Path to SSH private key (default: ~/.ssh/<key-name>.pem)")
    parser.add_argument("--instance-type", default="t3.medium", help="EC2 instance type")
    parser.add_argument("--storage", type=int, default=50, help="EBS storage in GB")
    parser.add_argument("--state", default="WA", help="US state for phone number")
    
    args = parser.parse_args()
    
    key_path = args.key_path or f"~/.ssh/{args.key_name}.pem"
    key_path = key_path.replace("~", subprocess.run(["echo", "$HOME"], capture_output=True, text=True, shell=True).stdout.strip() or "/home/ubuntu")
    
    # Check if key exists
    import os
    if not os.path.exists(os.path.expanduser(key_path)):
        # Try common locations
        for path in [f"./{args.key_name}.pem", f"/home/ubuntu/{args.key_name}.pem", f"~/{args.key_name}.pem"]:
            expanded = os.path.expanduser(path)
            if os.path.exists(expanded):
                key_path = expanded
                break
        else:
            print(f"WARNING: SSH key not found at {key_path}")
            print("FreeSWITCH will need to be configured manually.")
    
    print("="*64)
    print("ELEVENLABS SIP GATEWAY DEPLOYMENT")
    print("="*64)
    print(f"Region: {args.region}")
    print(f"Name: {args.name}")
    print(f"Instance Type: {args.instance_type}")
    print(f"Storage: {args.storage}GB")
    print()
    
    # Generate SIP password
    sip_password = secrets.token_urlsafe(12)
    
    # Deploy infrastructure
    vpc_id, subnet_id = find_vpc_and_subnet(args.region)
    sg_id = create_security_group(args.name, args.region, vpc_id)
    ami_id = get_latest_ubuntu_ami(args.region)
    instance_id, public_ip = launch_instance(
        args.name, args.region, sg_id, subnet_id, 
        ami_id, args.key_name, args.instance_type, args.storage
    )
    vc_id = create_voice_connector(args.name, args.region, public_ip)
    phone_number = provision_phone_number(args.region, vc_id, args.state)
    
    # Install and configure FreeSWITCH
    key_path_expanded = os.path.expanduser(key_path)
    if os.path.exists(key_path_expanded):
        install_freeswitch(public_ip, key_path_expanded, sip_password)
    else:
        print(f"\nWARNING: SSH key not found. Configure FreeSWITCH manually.")
        print(f"See: ~/.copilot/skills/elevenlabs-sip-gateway/references/freeswitch-config.md")
    
    # Print output
    print_output(phone_number, public_ip, sip_password, vc_id, instance_id, args.region)
    
    # Save deployment info
    output = {
        "phone_number": phone_number,
        "public_ip": public_ip,
        "sip_username": "elevenlabs-user",
        "sip_password": sip_password,
        "voice_connector_id": vc_id,
        "instance_id": instance_id,
        "security_group_id": sg_id,
        "region": args.region
    }
    
    with open(f"{args.name}-deployment.json", "w") as f:
        json.dump(output, f, indent=2)
    
    print(f"Deployment details saved to: {args.name}-deployment.json")

if __name__ == "__main__":
    main()

# ElevenLabs SIP Gateway

Deploy a complete SIP gateway that connects PSTN phone numbers to ElevenLabs Conversational AI using AWS Chime Voice Connector and FreeSWITCH.

## Features

- **One-command deployment** - Creates all AWS resources automatically
- **Pre-configured for ElevenLabs** - FreeSWITCH comes configured with ElevenLabs gateway
- **Ready-to-use credentials** - Outputs SIP trunk config to paste into ElevenLabs dashboard
- **SIP REFER support** - Enables call transfers to human agents

## Architecture

```
Phone Call (PSTN)
       ↓
Amazon Chime Voice Connector (claims phone number)
       ↓ UDP:5060
FreeSWITCH on EC2 (bridges protocols)
       ↓ TCP:5060
ElevenLabs SIP Trunk (sip.rtc.elevenlabs.io)
       ↓
Your ElevenLabs AI Agent
```

## Quick Start

```bash
python ~/.copilot/skills/elevenlabs-sip-gateway/scripts/deploy.py \
  --region us-west-2 \
  --name my-elevenlabs-gateway \
  --key-name my-ssh-key
```

## Prerequisites

- AWS CLI configured with appropriate permissions
- EC2 key pair in the target region
- ElevenLabs account with Conversational AI enabled

## Usage

### Basic Deployment

```bash
python scripts/deploy.py \
  --region us-west-2 \
  --name my-gateway \
  --key-name my-ssh-key
```

### With Custom Options

```bash
python scripts/deploy.py \
  --region us-east-1 \
  --name production-gateway \
  --key-name prod-key \
  --instance-type t3.large \
  --storage 100 \
  --state CA
```

### Options

| Option | Default | Description |
|--------|---------|-------------|
| `--region` | us-west-2 | AWS region |
| `--name` | (required) | Name prefix for resources |
| `--key-name` | (required) | EC2 key pair name |
| `--key-path` | ~/.ssh/{key-name}.pem | Path to SSH private key |
| `--instance-type` | t3.medium | EC2 instance type |
| `--storage` | 50 | EBS volume size in GB |
| `--state` | WA | US state for phone number |

## Output

The script outputs SIP trunk credentials ready to paste into ElevenLabs:

```
╔══════════════════════════════════════════════════════════════╗
║           ELEVENLABS SIP TRUNK CONFIGURATION                 ║
╠══════════════════════════════════════════════════════════════╣
║ Phone Number: +13602271564                                   ║
║                                                              ║
║ OUTBOUND CONFIGURATION (paste in ElevenLabs dashboard):      ║
║   Address: 34.211.38.47                                      ║
║   Transport: TCP  ← IMPORTANT!                               ║
║   Media Encryption: Allowed                                  ║
║   Username: elevenlabs-user                                  ║
║   Password: xK9mP2vL8nQ4                                     ║
╚══════════════════════════════════════════════════════════════╝
```

## ElevenLabs Configuration

1. Go to **ElevenLabs → Phone Numbers → Import SIP Trunk**
2. Enter the phone number from the output
3. In **Outbound Configuration**:
   - Address: IP from output
   - Transport: **TCP** (important!)
   - Media Encryption: Allowed
   - Username: elevenlabs-user
   - Password: from output
4. Assign an agent to handle calls
5. Call the phone number to test!

## Cost Estimates

| Resource | Cost |
|----------|------|
| EC2 t3.medium | ~$30/month |
| Chime phone number | ~$1/month |
| Chime inbound | ~$0.004/min |
| Chime outbound | ~$0.01/min |

For a low-volume POC (<1000 minutes/month): ~$35/month

## Files

```
elevenlabs-sip-gateway/
├── SKILL.md                    # Skill definition
├── README.md                   # This file
├── scripts/
│   └── deploy.py               # Deployment script
└── references/
    ├── freeswitch-config.md    # FreeSWITCH configuration
    └── troubleshooting.md      # Common issues
```

## Security Warning

⚠️ This is a POC deployment with open security groups. For production:
- Restrict security group rules to known IPs
- Use proper TLS certificates
- Enable authentication
- See the original chime-sip-gateway skill for security guidance

## License

MIT

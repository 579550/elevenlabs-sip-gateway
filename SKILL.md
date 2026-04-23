---
name: elevenlabs-sip-gateway
description: Deploy a SIP gateway connecting PSTN phone numbers to ElevenLabs Conversational AI. Creates Chime Voice Connector + FreeSWITCH on EC2, pre-configured for ElevenLabs. Outputs ready-to-paste SIP trunk credentials. Use when users want to connect a phone number to ElevenLabs, deploy voice AI with phone access, or set up ElevenLabs SIP trunk.
---

# ElevenLabs SIP Gateway

Deploy a complete SIP gateway that connects PSTN phone numbers to ElevenLabs Conversational AI.

## What This Skill Does

1. Creates AWS infrastructure (VPC handling, Security Group, EC2)
2. Deploys FreeSWITCH pre-configured for ElevenLabs
3. Sets up Chime Voice Connector with phone number
4. **Outputs SIP trunk credentials ready to paste into ElevenLabs dashboard**

## Architecture

```
Phone Call (PSTN)
       ↓
Amazon Chime Voice Connector
       ↓ UDP:5060
FreeSWITCH on EC2 (handles SIP REFER for transfers)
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

## Deployment Steps

### Step 1: Gather Requirements

Ask the user for:
- **Region**: AWS region (default: us-west-2)
- **Name**: Resource name prefix
- **Key Name**: EC2 SSH key pair name
- **Instance Type**: EC2 instance type (default: t3.medium)

### Step 2: Run Deployment

```bash
python ~/.copilot/skills/elevenlabs-sip-gateway/scripts/deploy.py \
  --region <REGION> \
  --name <NAME> \
  --key-name <KEY_NAME> \
  --instance-type <INSTANCE_TYPE>
```

### Step 3: Configure ElevenLabs

The script outputs SIP trunk credentials. User pastes them into ElevenLabs dashboard:

1. Go to ElevenLabs → Phone Numbers → Import SIP Trunk
2. Enter the **Phone Number** from output
3. In **Outbound Configuration**:
   - Address: `<EC2_PUBLIC_IP>` from output
   - Transport: **TCP** (important!)
   - Media Encryption: Allowed
   - Username: `elevenlabs-user`
   - Password: from output
4. Assign an agent to handle calls

### Step 4: Test

Call the phone number - your ElevenLabs agent should answer!

## Output Example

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
║                                                              ║
║ INBOUND CONFIGURATION:                                       ║
║   Your calls route: PSTN → Chime → FreeSWITCH → ElevenLabs   ║
║   No additional config needed for inbound.                   ║
╚══════════════════════════════════════════════════════════════╝
```

## SIP REFER Support (Call Transfers)

FreeSWITCH is configured to handle SIP REFER for transferring calls to human agents.

In your ElevenLabs agent, use:
```json
{
  "transfer_type": "sip_refer",
  "transfer_to_number": "+15551234567"
}
```

## Troubleshooting

See `references/troubleshooting.md` for common issues:
- "LiveKit" authentication errors (normal - ElevenLabs uses LiveKit internally)
- 480 Temporarily Unavailable
- Call not connecting

## Cost Estimates

- EC2 t3.medium: ~$30/month
- Chime phone number: ~$1/month  
- Chime usage: ~$0.004/min inbound, ~$0.01/min outbound
- Data transfer: ~$0.09/GB

For low-volume POC (<1000 minutes/month): ~$35/month

## Reference Files

- `references/freeswitch-config.md` - FreeSWITCH configuration details
- `references/troubleshooting.md` - Common issues and solutions

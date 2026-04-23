# Troubleshooting Guide

## Common Issues

### 1. "LiveKit" Authentication Errors

**Symptom:**
```
[WARNING] sofia_reg.c:2843 Cannot locate any authentication credentials to complete an authentication request for realm "LiveKit"
```

**Explanation:**
This is normal! ElevenLabs uses LiveKit internally for their SIP infrastructure. When ElevenLabs tries to send calls back to FreeSWITCH (for transfers or outbound), it shows "LiveKit" as the realm.

**Solution:**
- For inbound calls to ElevenLabs: No action needed, this is informational
- For ElevenLabs calling out to FreeSWITCH: Ensure the username/password in FreeSWITCH gateway matches what you configured in ElevenLabs dashboard

### 2. 480 Temporarily Unavailable / MANDATORY_IE_MISSING

**Symptom:**
Calls fail with SIP 480 error or "MANDATORY_IE_MISSING" in Chime logs.

**Cause:**
FreeSWITCH config is missing required parameters or has extra parameters breaking it.

**Solution:**
Use the minimal working config from `freeswitch-config.md`. Don't add extra SIP REFER params unless needed.

### 3. Calls Not Reaching FreeSWITCH

**Symptom:**
No SIP traffic in FreeSWITCH logs when calling the phone number.

**Checks:**
1. Verify Voice Connector origination:
   ```bash
   aws chime-sdk-voice get-voice-connector-origination \
     --voice-connector-id YOUR_VC_ID --region us-west-2
   ```

2. Ensure origination uses UDP:
   ```json
   {
     "Protocol": "UDP",
     "Port": 5060
   }
   ```

3. Check phone number association:
   ```bash
   aws chime-sdk-voice list-phone-numbers --region us-west-2 | grep YOUR_NUMBER
   ```

4. Verify security group allows UDP 5060:
   ```bash
   aws ec2 describe-security-groups --group-ids YOUR_SG_ID
   ```

### 4. Calls Connect But No Audio

**Symptom:**
Call connects, ElevenLabs agent answers, but no audio either direction.

**Checks:**
1. Verify RTP ports are open (16384-32767 UDP)
2. Check `ext-rtp-ip` is set to public IP in FreeSWITCH config
3. Verify FreeSWITCH is using `--network host` Docker flag

### 5. Call Doesn't End After Conversation

**Symptom:**
After saying goodbye, the call stays connected and ElevenLabs keeps talking.

**Cause:**
This is an ElevenLabs agent configuration issue, not FreeSWITCH.

**Solution:**
In your ElevenLabs agent settings, add:
- Instruction: "When the user says goodbye or the conversation is complete, end the call"
- Or configure the `end_call` tool in agent tools

### 6. Voice Connector Limit Reached

**Symptom:**
```
BadRequestException: checkCreateVoiceConnectorRegionalLimit:: aws account reached its regional voice connector limit
```

**Solution:**
Delete unused voice connectors:
```bash
# List voice connectors
aws chime-sdk-voice list-voice-connectors --region us-west-2

# Delete one
aws chime-sdk-voice delete-voice-connector --voice-connector-id VC_ID --region us-west-2
```

### 7. No VPC / Subnet Found

**Symptom:**
Deploy script fails with "No VPC found" or "No subnet found".

**Solution:**
The script tries to find existing VPCs. If none exist:
```bash
# Create a VPC
aws ec2 create-vpc --cidr-block 10.0.0.0/16 --region us-west-2

# Create a subnet
aws ec2 create-subnet --vpc-id VPC_ID --cidr-block 10.0.1.0/24 --region us-west-2

# Enable auto-assign public IP
aws ec2 modify-subnet-attribute --subnet-id SUBNET_ID --map-public-ip-on-launch
```

## Debugging Commands

### Check FreeSWITCH Status
```bash
docker exec freeswitch fs_cli -x "sofia status"
docker exec freeswitch fs_cli -x "sofia status gateway elevenlabs"
```

### Enable SIP Tracing
```bash
docker exec freeswitch fs_cli -x "sofia global siptrace on"
docker logs -f freeswitch 2>&1 | grep -E "(INVITE|BYE|REFER|200|480)"
```

### Check Chime Logs
```bash
# Enable SIP logging
aws chime-sdk-voice put-voice-connector-logging-configuration \
  --voice-connector-id YOUR_VC_ID \
  --logging-configuration EnableSIPLogs=true \
  --region us-west-2

# View logs in CloudWatch
aws logs filter-log-events \
  --log-group-name "/aws/ChimeVoiceConnectorSipMessages/YOUR_VC_ID" \
  --region us-west-2
```

### Test TCP Connectivity to ElevenLabs
```bash
nc -zv sip.rtc.elevenlabs.io 5060
```

## Architecture Reminder

```
PSTN Caller
    ↓
Chime Voice Connector (UDP 5060)
    ↓
FreeSWITCH (converts to TCP)
    ↓
ElevenLabs (TCP 5060, sip.rtc.elevenlabs.io)
```

Key points:
- Chime uses **UDP**
- ElevenLabs requires **TCP**
- FreeSWITCH bridges between them

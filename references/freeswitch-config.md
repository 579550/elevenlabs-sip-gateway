# FreeSWITCH Configuration Reference

## Working SIP Profile (internal.xml)

This configuration is tested and working with ElevenLabs:

```xml
<profile name="internal">
  <aliases></aliases>
  <gateways>
    <gateway name="elevenlabs">
      <param name="username" value="elevenlabs-user"/>
      <param name="password" value="YOUR_SIP_PASSWORD"/>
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
    
    <param name="sip-ip" value="$${local_ip_v4}"/>
    <param name="sip-port" value="5060"/>
    <param name="ext-sip-ip" value="YOUR_PUBLIC_IP"/>
    
    <param name="rtp-ip" value="$${local_ip_v4}"/>
    <param name="ext-rtp-ip" value="YOUR_PUBLIC_IP"/>
    <param name="rtp-timer-name" value="soft"/>
    
    <!-- G.711 codecs required for ElevenLabs -->
    <param name="inbound-codec-prefs" value="PCMU,PCMA"/>
    <param name="outbound-codec-prefs" value="PCMU,PCMA"/>
    <param name="inbound-late-negotiation" value="true"/>
    
    <param name="aggressive-nat-detection" value="true"/>
    <param name="apply-nat-acl" value="nat.auto"/>
    
    <!-- Accept calls without auth (from Chime) -->
    <param name="auth-calls" value="false"/>
    <param name="apply-inbound-acl" value="any_v4.auto"/>
    <param name="max-recv-rps" value="100"/>
    
    <param name="manage-presence" value="false"/>
    <param name="dtmf-type" value="rfc2833"/>
  </settings>
</profile>
```

## Dialplan for ElevenLabs (public/01_elevenlabs.xml)

Routes all inbound calls to ElevenLabs via TCP:

```xml
<include>
  <extension name="route_to_elevenlabs">
    <condition field="destination_number" expression="^(.*)$">
      <action application="set" data="effective_caller_id_number=${caller_id_number}"/>
      <action application="set" data="effective_caller_id_name=${caller_id_name}"/>
      <action application="log" data="INFO Routing to ElevenLabs: ${destination_number}"/>
      <action application="bridge" data="{sip_transport=tcp}sofia/gateway/elevenlabs/${destination_number}"/>
    </condition>
  </extension>
</include>
```

## Key Configuration Points

### 1. TCP Transport for ElevenLabs

ElevenLabs requires TCP transport. Must include `{sip_transport=tcp}` in bridge:

```xml
<action application="bridge" data="{sip_transport=tcp}sofia/gateway/elevenlabs/${destination_number}"/>
```

### 2. UDP for Chime Origination

Chime Voice Connector sends calls via UDP to port 5060. The profile listens on:
- UDP 5060 - For Chime inbound calls
- TCP 5060 - For ElevenLabs outbound responses

### 3. G.711 Codecs

Both Chime and ElevenLabs require G.711:
- PCMU (G.711 µ-law)
- PCMA (G.711 A-law)

### 4. No Authentication for Inbound

Chime doesn't send auth credentials, so:
```xml
<param name="auth-calls" value="false"/>
<param name="apply-inbound-acl" value="any_v4.auto"/>
```

## Manual Installation Commands

If the deployment script can't SSH, run these manually:

```bash
# Install Docker
sudo apt-get update && sudo apt-get install -y docker.io
sudo systemctl enable docker && sudo systemctl start docker

# Run FreeSWITCH
docker pull safarov/freeswitch:latest
docker run -d --name freeswitch --network host --restart unless-stopped safarov/freeswitch:latest

# Copy config files
docker cp internal.xml freeswitch:/etc/freeswitch/sip_profiles/internal.xml
docker cp 01_elevenlabs.xml freeswitch:/etc/freeswitch/dialplan/public/01_elevenlabs.xml

# Restart
docker restart freeswitch
```

## Useful Commands

```bash
# Check status
docker exec freeswitch fs_cli -x "sofia status"

# Check gateway
docker exec freeswitch fs_cli -x "sofia status gateway elevenlabs"

# View active calls
docker exec freeswitch fs_cli -x "show calls"

# Enable SIP trace (debugging)
docker exec freeswitch fs_cli -x "sofia global siptrace on"

# View logs
docker logs -f freeswitch

# Reload config
docker exec freeswitch fs_cli -x "reloadxml"
docker exec freeswitch fs_cli -x "sofia profile internal restart reloadxml"
```

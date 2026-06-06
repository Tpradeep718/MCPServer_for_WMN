from mcp.server.fastmcp import FastMCP
import subprocess, json
from parsers import (
    parse_ip_route, parse_ip_stats,
    parse_iw_dev, parse_iwconfig,
    parse_batctl_neighbors
)

mcp = FastMCP("wmn-mcp")

@mcp.tool()
def hello_world():
    """Test tool - confirms MCP server is running"""
    return "Hello from Wireless Mesh Network MCP Server!"

@mcp.tool()
def get_routing_table():
    """Get Linux IP routing table with gateway, device, and metric info"""
    try:
        raw = subprocess.run(["ip", "route"],
                             capture_output=True, text=True, timeout=5).stdout
        return parse_ip_route(raw)
    except Exception as e:
        return {"error": str(e)}

@mcp.tool()
def get_interface_stats(interface: str = ""):
    """Get RX/TX bytes, packets and errors for all network interfaces"""
    try:
        raw = subprocess.run(["ip", "-s", "link"],
                             capture_output=True, text=True, timeout=5).stdout
        results = parse_ip_stats(raw)
        if interface:
            results = [r for r in results if r["interface"] == interface]
        return results
    except Exception as e:
        return {"error": str(e)}

@mcp.tool()
def get_interface_config(interface: str = ""):
    """Get wireless config — channel, mode, ESSID, TX power for Wi-Fi interfaces"""
    try:
        iw_raw  = subprocess.run(["iw", "dev"],
                                  capture_output=True, text=True, timeout=5).stdout
        iw_conf = subprocess.run(["iwconfig"],
                                  text=True, timeout=5,
                                  stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT).stdout
        iw  = parse_iw_dev(iw_raw)
        iwc = parse_iwconfig(iw_conf)

        # merge by interface name
        merged = {}
        for item in iw:
            merged[item["interface"]] = item
        for item in iwc:
            name = item["interface"]
            if name in merged:
                merged[name].update(item)
            else:
                merged[name] = item

        results = list(merged.values())
        if interface:
            results = [r for r in results if r["interface"] == interface]
        return results
    except Exception as e:
        return {"error": str(e)}

@mcp.tool()
def list_neighbors(interface: str = "bat0"):
    """List all batman-adv mesh neighbors with last-seen time"""
    try:
        raw = subprocess.run(
            ["sudo", "batctl", "meshif", interface, "n"],
            text=True, timeout=5,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT
        ).stdout
        return parse_batctl_neighbors(raw)
    except Exception as e:
        return {"error": str(e)}

@mcp.tool()
def ping_neighbor(host: str, count: int = 4):
    """Ping a mesh neighbor and return RTT min/avg/max and packet loss"""
    try:
        raw = subprocess.run(
            ["ping", "-c", str(count), "-W", "2", host],
            capture_output=True, text=True, timeout=15
        )
        output = raw.stdout
        import re

        loss = re.search(r'(\d+)% packet loss', output)
        rtt  = re.search(r'rtt min/avg/max/mdev = ([\d.]+)/([\d.]+)/([\d.]+)', output)
        sent = re.search(r'(\d+) packets transmitted', output)
        recv = re.search(r'(\d+) received', output)

        return {
            "host":        host,
            "transmitted": int(sent.group(1)) if sent else count,
            "received":    int(recv.group(1)) if recv else 0,
            "loss_pct":    float(loss.group(1)) if loss else 100.0,
            "rtt_min_ms":  float(rtt.group(1)) if rtt else None,
            "rtt_avg_ms":  float(rtt.group(2)) if rtt else None,
            "rtt_max_ms":  float(rtt.group(3)) if rtt else None,
        }
    except Exception as e:
        return {"error": str(e)}

@mcp.tool()
def set_wifi_channel(interface: str, channel: int, token: str):
    """
    Change Wi-Fi channel on a mesh interface.
    Requires privilege token: wmn-secret-2024
    """
    VALID_TOKEN = "wmn-secret-2024"
    if token != VALID_TOKEN:
        return {"error": "privilege denied — invalid token"}
    if not (1 <= channel <= 13):
        return {"error": f"invalid channel {channel} — must be 1–13"}
    try:
        result = subprocess.run(
            ["sudo", "iw", "dev", interface, "set", "channel", str(channel)],
            capture_output=True, text=True, timeout=5
        )
        if result.returncode == 0:
            return {"success": True, "interface": interface, "new_channel": channel}
        else:
            return {"success": False, "error": result.stderr.strip()}
    except Exception as e:
        return {"error": str(e)}

if __name__ == "__main__":
    mcp.run()

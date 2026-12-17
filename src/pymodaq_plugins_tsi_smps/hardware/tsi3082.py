import socket
import pyvisa
from pymeasure.instruments.tsi import TSI3082

DEFAULT_IP = "169.254.238.237" #Modify to your corresponding USB IP address of your TSI3082 instrument 
DEFAULT_PORT = 3602 #Fixed port for TSI3082 instrument accoding to the manual


class TSI3082_Wrapper(TSI3082):
    def __init__(self, ip=DEFAULT_IP, port=DEFAULT_PORT, visa_library="@py", **kwargs):
        # Allow passing either a raw IP ("169.254.238.237") or a full VISA resource string
        if ip.startswith("TCPIP::"):
            resource_name = ip
        else:
            resource_name = f"TCPIP::{ip}::{port}::SOCKET"

        super().__init__(resource_name, visa_library=visa_library, **kwargs)

    def get_available_devices(candidate_ips=None, port=DEFAULT_PORT, timeout=0.5):
        """
        Checks which candidate IPs respond on port 3602 (replaces get_available_ports).
        """
        if candidate_ips is None:
            candidate_ips = [DEFAULT_IP]

        available = []
        for ip in candidate_ips:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.settimeout(timeout)
                if sock.connect_ex((ip, port)) == 0:
                    available.append(ip)
        return available

    def list_visa_resources(visa_library="@py"):
        """
        Optional: lists all TCPIP resources detected by PyVISA-py.
        """
        rm = pyvisa.ResourceManager(visa_library)
        return [res for res in rm.list_resources() if res.startswith("TCPIP")]
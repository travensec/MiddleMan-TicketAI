# Network and VPN

## Contoso VPN (GlobalConnect)
Keywords: VPN connect home remote error 809 GlobalConnect
Working from home or travelling, connect with the GlobalConnect app before opening internal sites. It uses ports UDP 500 and 4500; error 809 almost always means the home router, hotel, or public Wi-Fi is blocking those ports. Try a phone hotspot to confirm, and restart the home router.

## VPN connected but internal sites don't load
Keywords: VPN connected intranet internal sites DNS won't load
Disconnect and reconnect GlobalConnect. If Google works but intranet.contoso-demo.com doesn't, it's usually DNS: run ipconfig /flushdns, reconnect, and try again. Send IT the output of nslookup intranet.contoso-demo.com if it still fails.

## Office Wi-Fi
Keywords: Wi-Fi wireless network internet connected no internet office
Use CONTOSO-CORP on Contoso laptops (it connects automatically). CONTOSO-GUEST is for visitors and personal phones and can't reach internal systems.

## Printers
Keywords: printer print printing offline jam garbage symbols driver
Office printers use Follow-Me printing: print to "Contoso-FollowMe" and release the job at any printer with your badge. Printer drivers install from Company Portal. If pages print as random symbols, cancel the job and reinstall the "Contoso-FollowMe" printer from Company Portal.

## Outages affecting many people
Keywords: outage everyone many people whole floor team down nobody internet phones
If several people near you lose network, phones, or a shared system at once, report it once through MiddleMan with the location and how many people are affected. IT posts outage updates at status.contoso-demo.com.

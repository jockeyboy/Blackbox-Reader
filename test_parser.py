from blackbox_parser import *
S='''Log.txt for X-Plane 12.2.1-r1-ab13dbf0 (build 122103 Intel 64-bit, Vulkan 937c)
Windows 10.0 (build 26200/2)
CPU type: 12th Gen Intel Core i5-12400F - Speed: 2.4-2.8 GHz - Cores: 12
Physical Memory (total for computer): 17015054336
X-System folder:'C:\\XPlane12/X-Plane 12/', case sensitive=0
0:00:00.000 I/GFX/VK: Vulkan Device       : NVIDIA GeForce RTX 4070 (9fa5000000)
0:00:00.000 I/GFX/VK: Vulkan Driver       : 576.2.0
Loaded: C:\\XPlane12/X-Plane 12/Resources/plugins/PluginAdmin/64/win.xpl (xpsdk.examples.pluginadmin).
Loaded: C:\\XPlane12/X-Plane 12/Resources/plugins/LiveTraffic/win_x64/LiveTraffic.xpl (x).
Loaded: C:\\XPlane12/X-Plane 12/Resources/plugins/FlyWithLua/64/win.xpl (x).
FlyWithLua: System Dir: C:\\XPlane12/X-Plane 12/
0:00:00.000 E/PLG: Plugin LiveTraffic/win_x64/LiveTraffic.xpl: Sim is not yet started - Position is unset
0:00:00.000 E/PLG: Plugin Airfoillabs XJet: Sim is not yet started - Position is unset
2026-03-12 09:16:08 BetterPushback[bp.c:1222]: WARN: Aircraft not on the ground.
[XJet] 2026-03-12 09:16:03,427 [INFO] GlobalPlugin - XJet plugin enabled.
[X-Plane]: Dataref sim/private/x is already registered by X-Plane
[X Airline Snow - v1.4.1-beta.2] INFO: Pre-processing GRIB file
0:00:10.000 E/APT: The airport ETOU (Wiesbaden Erbenheim AAF) has lost some controllers due to bad frequencies.
0:00:38.904 E/SYS: +-------------------------
0:00:38.904 E/SYS: MACIBM_alert: There was a problem loading the scenery package:
0:00:38.904 E/SYS: MACIBM_alert: Custom Scenery/KDXR - Danbury/
0:00:38.904 E/SCN: Failed to find resource 'Aircraft/C172.obj', referenced from scenery package 'Custom Scenery/KDXR - Danbury/'.
0:00:38.904 E/SCN: Unable to locate object: Aircraft/C172.obj
0:00:38.904 E/SCN: Unable to locate object: Aircraft/Baron <b>.obj
0:00:39.000 W/SCN: The art asset 'PP146-lib/GroundTextures/CarTireTracks.lin' could not be found.
no errors found
0:03:12.500 I/FLT: network ok
--=={This application has crashed because of the plugin: LiveTraffic}==--
'''
def test_all():
    g=parse_text(S); by=lambda s:next(l for l in g.lines if s in l.raw)
    assert g.crashed and g.crash_plugin=="LiveTraffic" and g.duration=="3 min 12 s"
    assert by("Vulkan Device").area=="Graphics"
    assert by("E/PLG: Plugin Live").source=="LiveTraffic" and by("Airfoil").source=="Airfoillabs XJet"
    x=by("BetterPushback"); assert (x.level,x.source)==("Warning","BetterPushback")
    assert by("Airline Snow").source=="X Airline Snow" and by("Dataref").source==""
    assert by("FlyWithLua: Sys").source=="FlyWithLua"
    assert by("ETOU").area=="Airports" and by("no errors").level=="Other" and by("+---").level=="Other"
    assert g.missing==[("PP146-lib/GroundTextures/CarTireTracks.lin","",1),("Aircraft/Baron <b>.obj","KDXR - Danbury",1),("Aircraft/C172.obj","KDXR - Danbury",2)],g.missing
    assert g.plugins[0].name=="LiveTraffic" and g.plugins[0].crashes==1
    assert g.system["Operating system"]=="Windows 11 (build 26200)" and g.system["Memory"]=="15.8 GB" and g.system["Graphics card"]=="NVIDIA GeForce RTX 4070",g.system
    assert parse_text("--=={This application has crashed!}==--").crashed
    assert not parse_text("").crashed
    assert "LiveTraffic" in summary_text(g)
def test_real_world_shapes():
    # shapes seen in real logs
    g=parse_text("""macOS: Version 15.7.1 (Build 24G231)
[DEFAULT ERROR]: Can't start. Invalid SASL module configuration.
Failed: /X-Plane 12/Resources/plugins/SASLFree/64/mac.xpl. (The plugin refused to start by returning 0 from XPluginStart.)
[WALKAROUND INFO]: starting
Loaded: /X-Plane 12/Resources/plugins/Walkaround/64/mac.xpl (x).
[WALKAROUND ERROR]: [STACK]:| Fail to get parameter
[copilot_main/win.xpl]: hello
0:00:00.000 I/wmgr: Monitor 0
----- X-Plane has shut down -----""")
    t={x.name:(x.errors,x.status) for x in g.plugins}
    assert t=={"SASLFree":(2,"Failed"),"Walkaround":(1,"Loaded"),"copilot_main":(0,"")},t
    assert g.shut_down and not g.crashed and g.system["Operating system"].startswith("macOS 15.7.1")
    g=parse_text("data=xFAL3   --=={UUID: 201e11b2-e577-420c-b41e-c0b7ea079f79}==--\\nupload successful".replace("\\n",chr(10)))
    assert g.crashed and not g.crash_plugin and g.crash_id.startswith("201e") and g.crash_index==0
if __name__=="__main__": test_all(); test_real_world_shapes(); print("ok"); print(parse_text(S).system)

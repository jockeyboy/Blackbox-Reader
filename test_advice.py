import blackbox_advice as ad
import blackbox_parser as bp
import blackbox_share as sh


def run(text):
    log = bp.parse_text(text)
    found, unknown = ad.analyse(log)
    ranked, note = ad.suspects(log, found)
    return log, found, unknown, ranked, note


def test_fixes():
    _, f, unknown, _, _ = run(
        "0:00:00.000 E/JOY: UNCALIBRATED AXIS DETECTED: LED Box (VID:1PID:2) Axis #0, assigned to joy_use_ptch, has\n"
        "0:00:00.000 E/JOY: UNCALIBRATED AXIS DETECTED: Pad (VID:1PID:2) Axis #0, assigned to joy_use_none, has\n"
        "Failed: /X/Resources/plugins/SASLFree/64/mac.xpl. (refused)\n"
        "0:00:00.000 E/HTTP: Error: Out of memory (for URL http://x\n"
        "0:00:01.000 E/SCN: Failed to find resource 'Lib/a.obj', referenced from scenery package 'Custom Scenery/P/'.\n"
        "0:00:01.000 E/XYZ: something nobody has seen before\n"
        "0:00:02.000 E/GFX: VK_ERROR_DEVICE_LOST")
    got = {x.title: x.severity for x in f}
    assert got == {
        "LED Box is not calibrated": ad.FIX, "SASLFree failed to load": ad.FIX,
        "The graphics card stopped responding": ad.FIX, "1 scenery file missing": ad.FIX,
        "Unused controls are not calibrated": ad.IGNORE,
        "X-Plane could not download something": ad.CHECK}, got
    assert len(unknown) == 1


def test_suspects():
    crash = "--=={This application has crashed because of the plugin: Foo}==--"
    _, _, _, r, _ = run("[Bar ERROR]: broke\n0:00:01.000 I/SCN: x\n" + crash)
    assert [(s.name, s.strength) for s in r] == [("Foo", ad.STRONG), ("Bar", ad.SOME)], r
    _, _, _, r, note = run("0:00:01.000 I/SCN: x\n3:00:00.000 I/IDENT: Getting certificate from disk...\n"
                           "--=={This application has crashed!}==--")
    assert not r and "2 h 59 min" in note
    assert run("----- X-Plane has shut down -----")[3] == []


def test_share():
    text = ("X-System folder:'/home/captain/Lee's Games/X-Plane 12/', case sensitive=1\n"
            "Loaded: /home/captain/Lee's Games/X-Plane 12/Resources/plugins/A/64/lin.xpl (x)\n"
            "open C:\\Users\\Black Beard\\Documents\\notes.txt\nhello captain, version 1.2.3\n"
            "0:00:00.000 I/NET: eth0 192.168.0.24 and fd19:f3f1::1 and 127.0.0.1\n"
            "X-Plane on SHIP-PC (_tcp) mail a.b@example.com token=abc123 SimBrief ID: 55512\n"
            "--=={UUID: 201e11b2-e577-420c-b41e-c0b7ea079f79}==--")
    out, hidden = sh.make_safe(text)
    for secret in ("captain", "Lee's", "Black Beard", "192.168", "fd19", "SHIP-PC", "example.com", "abc123", "55512"):
        assert secret not in out, (secret, out)
    for kept in ("<X-Plane>/Resources/plugins/A/64/lin.xpl", "notes.txt", "0:00:00.000", "127.0.0.1", "1.2.3", "201e11b2"):
        assert kept in out, (kept, out)
    assert len(out.split("\n")) == len(text.split("\n"))
    assert "captain" not in sh.make_safe_like(text, "hello captain")


if __name__ == "__main__":
    test_fixes()
    test_suspects()
    test_share()
    print("ok")

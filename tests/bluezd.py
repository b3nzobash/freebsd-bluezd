# dbus-run-session -- python3.12 -I bluezd.py <bluezd>
import sys,struct,os,tempfile,re,json,socket,threading,time
SRC=sys.argv[1]; sys.argv=['bluezd','--session']; T=tempfile.mkdtemp(); os.environ['BLUEZD_STATE_DIR']=T; os.environ['BLUEZD_LEDIR']='/nonexistent'
g={'__name__':'bz'};exec(compile(open(SRC).read(),'bluezd','exec'),g)
import dbus,dbus.service,dbus.mainloop.glib
from gi.repository import GLib
dbus.mainloop.glib.DBusGMainLoop(set_as_default=True); logs=[]
g['log']=lambda m,p=0:(logs.append(m),print('   log:',m)); g['HOSTS']=T+'/hosts'; g['BTHIDD_CONF']=T+'/bthidd.conf'; g['HCSECD_KEYS']=g['HCSECD_CONF']='/nonexistent'
PH,HS='d0:00:00:00:00:01','66:00:00:00:00:02'
json.dump({'devices':{PH:{'name':'Phone','class':0x5a020c,'key':'00'*16,'key_type':0,'pin':'1234','uuids':[g['uuid16'](0x110a)]},HS:{'name':'Headset','class':0x240404,'key':'11'*16,'key_type':0,'pin':'0000','hfp_channel':4,'uuids':[g['uuid16'](0x110b),g['uuid16'](0x111e)]}}},open([v for k,v in g.items() if isinstance(v,str) and v.startswith(T) and v.endswith('.json')][0],'w'))
regs=[]; conns=[]
def sdpd():
    l=socket.socket(socket.AF_UNIX); l.bind(T+'/sdp'); l.listen(4)
    while 1:
        c,_=l.accept(); conns.append(c)
        def one(c):
            while 1:
                d=c.recv(200)
                if not d: return
                regs.append(d); c.sendall(b'\1\0\1\0\6\0\0'+bytes([0,0,0,len(regs)]))
        threading.Thread(target=one,args=(c,),daemon=True).start()
threading.Thread(target=sdpd,daemon=True).start(); g['SDP_SOCKET']=T+'/sdp'
sent=[]; sync=[]
class HCI:
    def __init__(s,*a):pass
    def cmd(s,ogf,ocf,p=b''): sent.append(((ogf,ocf),p))
    def close(s):pass
g['HCI']=HCI; ctl=[]
def hcc(*a): ctl.append(a); return {'read_bd_addr':(0,'BD_ADDR: 11:22:33:44:55:66'),'read_local_name':(0,'Local name: freebsd (ubt0)'),'read_class_of_device':(0,'Class: ff:01:0c')}.get(a[0],(0,''))
g['hccontrol']=hcc
# a controller that refuses Simple Pairing until it is reset, as seen on the AX201
st={'reset':False}
def hsync(op,p=b'',timeout=3):
    sync.append(op)
    if op==g['OP_RESET']: st['reset']=True
    if op==g['OP_WRITE_SSP_MODE']: return b'\0' if st['reset'] else b'\x0c'
    return b'\0\1' if op==g['OP_READ_SSP_MODE'] else b'\0'
g['hci_sync']=hsync; g['run']=lambda *a,**k:(0,''); g['hfp_battery']=lambda *a:None
started=[]
class AI:
    def __init__(s,c,d,al,pr): s.profile=pr;s.running=True;s.dsp='x'
    def start(s): started.append('audio')
    def stop(s): pass
g['AudioInstance']=AI; uu=[]; g['sdp_query']=lambda a:(list(uu),None,4)
bus=dbus.SessionBus(); bn=dbus.service.BusName('org.bluez',bus); core=g['Core'](bus); calls=[]; answer=[True]
class Agent(dbus.service.Object):
    def _r(s,*a):
        calls.append(a)
        if not answer[0]: raise dbus.exceptions.DBusException('no',name='org.bluez.Error.Rejected')
    @dbus.service.method('org.bluez.Agent1',in_signature='ou')
    def RequestConfirmation(s,d,n): s._r('confirm',int(n))
    @dbus.service.method('org.bluez.Agent1',in_signature='o')
    def RequestAuthorization(s,d): s._r('authorize')
    @dbus.service.method('org.bluez.Agent1',in_signature='o',out_signature='s')
    def RequestPinCode(s,d): s._r('pin'); return '0000'
    @dbus.service.method('org.bluez.Agent1',in_signature='ouq')
    def DisplayPasskey(s,d,n,e): s._r('display',int(n))
    @dbus.service.method('org.bluez.Agent1')
    def Cancel(s): calls.append(('cancel',))
b2=dbus.bus.BusConnection(os.environ['DBUS_SESSION_BUS_ADDRESS']); ag=Agent(b2,'/agent'); me=b2.get_unique_name()
core.register_agent(me,'/agent','DisplayYesNo'); core.default_agent(me,'/agent')
loop=GLib.MainLoop()
def spin(ms=300): GLib.timeout_add(ms,loop.quit); loop.run()
def ops(): o=[x[0] for x in sent]; sent.clear(); return o
spin(800); A=g['addr_to_bytes']
assert core.ssp and sync[0]==g['OP_WRITE_SCAN'] and sync.count(g['OP_WRITE_SSP_MODE'])==2
assert not core.device(PH).paired and core.device(HS).paired; print('ok: Simple Pairing on after reset; old phone key dropped, headset kept')
P=core.adapter.interfaces()[g['IF_ADAPTER']]; assert P['Name']=='freebsd' and P['Class']==0x3e010c,(P['Name'],hex(P['Class']))
e=[p for o,p in sent if o==g['OP_WRITE_EIR']][-1]; assert len(e)==241 and e[1:10]==b'\x08\x09freebsd' and e[10:20]==b'\x09\x03\x0a\x11\x0c\x11\x1f\x11\x05\x11'; long=g['eir_data']('ї'*200,g['SERVICES']); assert len(long)==241
assert len(regs)==1 and regs[0][5:7]==b'\x11\x05',regs; print('ok: name, class, inquiry response, files announced, audio not')
conns[-1].shutdown(2); conns[-1].close(); [spin(1000) for _ in range(9) if len(regs)<2]; assert len(regs)==2,len(regs); print('ok: announced again after sdpd restart')
scan=lambda:[a[1] for a in ctl if a[0]=='write_scan_enable'][-1]
assert scan()=='2'; core.start_discovery(me); assert scan()=='3'; core.stop_discovery(me); assert scan()=='2'; core.set_discoverable(True); assert scan()=='3'; core.set_discoverable(False); assert scan()=='2'; print('ok: visible while searching and on request')
def pair(ad,uuids,io,h,ok=True,incoming=False,num=123456):
    uu[:]=[g['uuid16'](u) for u in uuids]; answer[0]=ok; calls.clear(); started.clear(); sent.clear(); res=[]; d=core.device(ad); a=A(ad); Hh=struct.pack('<H',h)
    if not incoming: core.pair(d,me,lambda:res.append('ok'),lambda e:res.append(e.get_dbus_name()))
    core.on_event(3,b'\0'+Hh+a+b'\1\0')
    if io=='pin': core.on_event(0x16,a); spin(); assert g['OP_PIN_REPLY'] in ops(); kt=0
    else:
        core.on_event(0x31,a); assert g['OP_IO_CAP_REPLY'] in ops(); core.on_event(0x32,a+bytes([io,0,0])); kt=5
        core.on_event(0x33,a+struct.pack('<I',num)); spin()
        if not ok: assert g['OP_CONFIRM_NEG'] in ops(); return d,res
        assert g['OP_CONFIRM_REPLY'] in ops(); core.on_event(0x36,b'\0'+a)
    core.on_event(0x18,a+bytes(range(16))+bytes([kt]))
    if not incoming: core.on_event(6,b'\0'+Hh)
    if kt: core.on_event(8,b'\0'+Hh+b'\1')
    spin(1500); return d,res
d,r=pair(PH,[0x110a,0x1105],1,11); assert r==['ok'] and d.paired and calls==[('confirm',123456)] and not started,(r,calls,started); print('ok: phone, codes compared')
core.remove_device(d.path); d,r=pair(PH,[0x110a],1,12,incoming=True); assert d.paired and calls==[('confirm',123456)]; print('ok: phone pairs from its side')
d,r=pair('d0:00:00:00:00:09',[0x110a],1,13,ok=False); assert not d.paired and 'Rejected' in r[0]; print('ok: refused')
core.device('66:00:00:00:00:03').info['class']=0x240404; d,r=pair('66:00:00:00:00:03',[0x110b,0x111e],'pin',14); assert d.paired and calls==[] and started==['audio']; print('ok: PIN headset, nobody asked')
d,r=pair('66:00:00:00:00:04',[0x110b,0x111e],3,15); assert d.paired and started==['audio']; print('ok: modern headset')
started.clear(); ops(); d=core.device(HS); core.on_event(3,b'\0'+struct.pack('<H',20)+A(HS)+b'\1\0'); assert g['OP_AUTH_REQ'] not in ops(); core.on_event(0x17,A(HS)); assert g['OP_LINK_KEY_REPLY'] in ops(); spin(2300); assert started==['audio']; print('ok: Headset reconnects as before')
# one clock for all links
ops(); H=struct.pack('<H',20); d.info['x']=1; spin(3300); o=[x for x in sent if x[0]==g['OP_SWITCH_ROLE']]; assert any(x[1]==A(HS)+b'\0' for x in o),o
core.on_event(0x12,b'\0'+A(HS)+b'\0'); assert sent[-1]==(g['OP_WRITE_LINK_POLICY'],H+b'\4\0') and d.leads is False
core.on_event(0x12,b'\0'+A(HS)+b'\1'); assert d.leads; core.on_event(0x12,b'\x21'+A(HS)+b'\0'); sent.clear(); core.take_lead(d,99); assert not sent; print('ok: we lead every link')
sent.clear(); core.le_scan(False); g['LE']=True; core.le_scan(True); assert [p for o,p in sent if o==g['OP_LE_SCAN_PARAMS']][-1][3:5]==b'\x18\0'; g['LE']=False; core.discovering=True; core.inquiry(); assert sent[-1][1][3]==2; core.discovering=False; print('ok: less scanning next to music')
# controller that never accepts it, with a link open: no reset
sync.clear(); st['reset']=False; g['hccontrol']=lambda *a:(0,'x 256 ACL 0 MAST NONE 0 0 OPEN') if a[0]=='read_connection_list' else hcc(*a); core.enable_ssp(); assert not core.ssp and g['OP_RESET'] not in sync; print('ok: no reset under open links')
core.shutdown(); print('ALL OK')

# dbus-run-session -- python3.12 -I obex.py <bluez-obexd>: files pushed by a phone, and to ourselves
import os,sys,socket,struct,subprocess,tempfile,time,random,threading
import dbus,dbus.service,dbus.mainloop.glib
from gi.repository import GLib
dbus.mainloop.glib.DBusGMainLoop(set_as_default=True); T=tempfile.mkdtemp(); O='org.bluez.obex.'
p=subprocess.Popen(['/usr/local/bin/python3.12','-I',sys.argv[1],'-d'],env={**os.environ,'OBEXD_TEST_PORT':'28117'}); time.sleep(1.5)
bus=dbus.SessionBus(); loop=GLib.MainLoop(); dest=['']; states=[]
def spin(ms): GLib.timeout_add(ms,loop.quit); loop.run()
class Agent(dbus.service.Object):
    @dbus.service.method(O+'Agent1',in_signature='o',out_signature='s')
    def AuthorizePush(s,t):
        if not dest[0]: raise dbus.exceptions.DBusException('no',name=O+'Error.Rejected')
        return dest[0]
ag=Agent(bus,'/agent'); bus.add_signal_receiver(lambda i,c,v:states.append(str(c.get('Status',''))),'PropertiesChanged')
bus.get_object(O[:-1],'/org/bluez/obex').RegisterAgent('/agent',dbus_interface=O+'AgentManager1')
def pk(op,b=b''): return struct.pack('>BH',op,3+len(b))+b
def nm(s): b=(s+'\0').encode('utf-16-be'); return struct.pack('>BH',1,3+len(b))+b
def push(name,data,chunk=900):
    r=[]
    def go():
        c=socket.create_connection(('127.0.0.1',28117)); c.settimeout(10)
        def rq(x):
            c.sendall(x); h=c.recv(3)
            if not h: r.append(None); raise EOFError
            n=struct.unpack('>H',h[1:])[0]-3; n and c.recv(n); return h[0]
        try:
            assert rq(pk(0x80,struct.pack('>BBH',16,0,1000)))==0xa0; parts=[data[i:i+chunk] for i in range(0,len(data),chunk)] or [b'']
            for i,x in enumerate(parts):
                last=i==len(parts)-1; h=(nm(name)+b'\xc3'+struct.pack('>I',len(data)) if i==0 else b'')+struct.pack('>BH',0x49 if last else 0x48,3+len(x))+x
                a=rq(pk(0x82 if last else 2,h))
                if a not in (0x90,0xa0): break
            r.append(a)
        except EOFError: pass
        c.close()
    threading.Thread(target=go,daemon=True).start(); e=time.time()+15
    while not r and time.time()<e: spin(50)
    return r[0]
d=random.randbytes(200001); dest[0]=T+'/cache/obexd/фото.jpg'; states.clear(); assert push('фото.jpg',d)==0xa0 and open(dest[0],'rb').read()==d; spin(300); assert 'complete' in states; print('ok: accepted into a folder that did not exist')
dest[0]='/etc/nope/x'; states.clear(); assert push('x',b'abc')==0xd0; spin(300); assert 'error' in states; print('ok: cannot be written, told so')
dest[0]=''; assert push('x',b'abc')==0xc3; print('ok: refused'); dest[0]=T+'/e'; assert push('empty',b'')==0xa0 and open(T+'/e').read()==''; print('ok: empty file')
p.terminate(); print('ALL OK')

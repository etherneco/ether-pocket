// QMI LOC assistance on Debian's libqmi 1.36. Wire definitions follow upstream
// data/qmi-service-loc.json (UTC time became a generated API in libqmi 1.38).
#include <libqmi-glib.h>
#include <libqrtr-glib.h>
#include <QCoreApplication>
#include <QFile>
#include <QJsonDocument>
#include <QJsonObject>
#include <QJsonArray>
#include <QtEndian>
#include <functional>
#include <stdexcept>
#include <cstdio>

static void emitJson(const QJsonObject &row){auto b=QJsonDocument(row).toJson(QJsonDocument::Compact);puts(b.constData());fflush(stdout);}
static void check(GError *e){if(e){QString s=QString::fromUtf8(e->message);g_error_free(e);throw std::runtime_error(s.toStdString());}}
static void await(const std::function<void(GAsyncReadyCallback,gpointer)> &start,const std::function<void(GObject*,GAsyncResult*)> &finish){
 struct Context {GMainLoop *loop;std::function<void(GObject*,GAsyncResult*)> finish;std::exception_ptr error;};
 Context c{g_main_loop_new(nullptr,FALSE),finish,{}};
 start([](GObject *o,GAsyncResult *r,gpointer p){auto &c=*static_cast<Context*>(p);try{c.finish(o,r);}catch(...){c.error=std::current_exception();}g_main_loop_quit(c.loop);},&c);
 g_main_loop_run(c.loop);g_main_loop_unref(c.loop);if(c.error)std::rethrow_exception(c.error);
}
template<class T> static QByteArray wire(T value){value=qToLittleEndian(value);return QByteArray(reinterpret_cast<const char*>(&value),sizeof(value));}
static QByteArray tlv(QmiMessage *m,guint8 id){guint16 size=0;auto p=qmi_message_get_raw_tlv(m,id,&size);return p?QByteArray(reinterpret_cast<const char*>(p),size):QByteArray();}
static void add(QmiMessage *m,guint8 id,const QByteArray &v){GError *e=nullptr;qmi_message_add_raw_tlv(m,id,reinterpret_cast<const guint8*>(v.constData()),v.size(),&e);check(e);}

class Loc {
 QrtrBus *bus=nullptr;QmiDevice *device=nullptr;QmiClient *client=nullptr;
 bool started=false;
public:
 Loc(){
  GError *e=nullptr;
  await([](auto cb,auto p){qrtr_bus_new(1000,nullptr,cb,p);},[&](auto,auto r){bus=qrtr_bus_new_finish(r,&e);check(e);});
  auto node=qrtr_bus_get_node(bus,0);if(!node)throw std::runtime_error("QRTR node 0 unavailable");
  await([&](auto cb,auto p){qmi_device_new_from_node(node,nullptr,cb,p);},[&](auto,auto r){device=qmi_device_new_from_node_finish(r,&e);check(e);});g_object_unref(node);
  await([&](auto cb,auto p){qmi_device_open(device,QMI_DEVICE_OPEN_FLAGS_NONE,5,nullptr,cb,p);},[&](auto,auto r){qmi_device_open_finish(device,r,&e);check(e);});
  await([&](auto cb,auto p){qmi_device_allocate_client(device,QMI_SERVICE_LOC,QMI_CID_NONE,5,nullptr,cb,p);},[&](auto,auto r){client=qmi_device_allocate_client_finish(device,r,&e);check(e);});
 }
 ~Loc(){
  if(started)try{request(0x23,{{1,QByteArray(1,char(209))}},false);}catch(...){}
  try{GError *e=nullptr;if(client)await([&](auto cb,auto p){qmi_device_release_client(device,client,QMI_DEVICE_RELEASE_CLIENT_FLAGS_RELEASE_CID,5,nullptr,cb,p);},[&](auto,auto r){qmi_device_release_client_finish(device,r,&e);check(e);});
   if(device)await([&](auto cb,auto p){qmi_device_close_async(device,5,nullptr,cb,p);},[&](auto,auto r){qmi_device_close_finish(device,r,&e);check(e);});
  }catch(const std::exception &e){emitJson({{"event","assistance-cleanup-error"},{"error",e.what()}});}
  g_clear_object(&client);g_clear_object(&device);g_clear_object(&bus);
 }
 void start(){request(0x21,{{1,wire<quint64>(0x1f3)}},false);request(0x22,{{1,QByteArray(1,char(209))},{0x10,wire<quint32>(1)},{0x12,wire<quint32>(1)},{0x13,wire<quint32>(1000)}},false);started=true;}
 QMap<int,QByteArray> request(guint16 id,const QMap<int,QByteArray> &fields={},bool indication=true){
  struct Ind {guint16 id;bool received=false;QMap<int,QByteArray> fields;GMainLoop *loop=nullptr;};Ind ind{id};
  auto handler=g_signal_connect(device,QMI_DEVICE_SIGNAL_INDICATION,G_CALLBACK(+[](QmiDevice*,QmiMessage *m,gpointer p){auto &i=*static_cast<Ind*>(p);if(qmi_message_get_service(m)!=QMI_SERVICE_LOC||qmi_message_get_message_id(m)!=i.id)return;
   i.received=true;for(int t=1;t<256;t++){auto v=tlv(m,t);if(!v.isEmpty())i.fields[t]=v;}if(i.loop)g_main_loop_quit(i.loop);}),&ind);
  auto msg=qmi_message_new(QMI_SERVICE_LOC,qmi_client_get_cid(client),qmi_client_get_next_transaction_id(client),id);
  for(auto it=fields.begin();it!=fields.end();++it)add(msg,it.key(),it.value());
  try{
   await([&](auto cb,auto p){qmi_device_command_full(device,msg,nullptr,8,nullptr,cb,p);},[&](auto,auto r){GError *e=nullptr;auto response=qmi_device_command_full_finish(device,r,&e);check(e);auto result=tlv(response,2);qmi_message_unref(response);if(result.size()!=4||qFromLittleEndian<quint16>(result.constData())!=0)throw std::runtime_error("QMI request rejected: "+result.toHex().toStdString());});
   if(indication){
    if(!ind.received){ind.loop=g_main_loop_new(nullptr,FALSE);auto timer=g_timeout_add_seconds(8,+[](gpointer p)->gboolean{g_main_loop_quit(static_cast<Ind*>(p)->loop);return G_SOURCE_CONTINUE;},&ind);g_main_loop_run(ind.loop);g_source_remove(timer);g_main_loop_unref(ind.loop);ind.loop=nullptr;}
    if(!ind.received)throw std::runtime_error("QMI indication timeout");
    auto status=ind.fields.value(1);if(status.size()!=4||qFromLittleEndian<quint32>(status.constData())!=0)throw std::runtime_error("LOC operation rejected: "+status.toHex().toStdString());
   }
  }catch(...){g_signal_handler_disconnect(device,handler);qmi_message_unref(msg);throw;}
  g_signal_handler_disconnect(device,handler);qmi_message_unref(msg);return ind.fields;
 }
};

int main(int argc,char **argv){QCoreApplication app(argc,argv);auto args=app.arguments();try{
 Loc loc;
 if(args.contains("--unlock")){loc.request(0x3a,{{1,wire<quint32>(QMI_LOC_LOCK_TYPE_NONE)}});emitJson({{"event","assistance-engine"},{"unlocked",true}});}
 if(args.contains("--session"))loc.start();
 auto sources=loc.request(0x36);QJsonArray servers;auto list=sources.value(0x11);if(!list.isEmpty()){int offset=1;for(int n=0;n<quint8(list[0])&&offset<list.size();n++){int size=quint8(list[offset++]);if(offset+size>list.size())break;servers.append(QString::fromUtf8(list.mid(offset,size)));offset+=size;}}
 auto limits=sources.value(0x10);emitJson({{"event","assistance-sources"},{"servers",servers},{"limits",QString::fromLatin1(limits.toHex())}});
 if(args.contains("--time")){loc.request(0x38,{{1,wire<quint64>(g_get_real_time()/1000)},{2,wire<quint32>(60000)}});emitJson({{"event","assistance-time"},{"accepted",true},{"uncertaintyMs",60000}});}
 int x=args.indexOf("--xtra");if(x>=0&&x+1<args.size()){
  QFile f(args[x+1]);if(!f.open(QIODevice::ReadOnly)||f.size()<100||f.size()>1024*1024)throw std::runtime_error("Invalid assistance file size");auto data=f.readAll();const int parts=(data.size()+1023)/1024;
  for(int part=1;part<=parts;part++){
   auto chunk=data.mid((part-1)*1024,1024);
   QMap<int,QByteArray> fields{{1,wire<quint32>(data.size())},{2,wire<quint16>(parts)},
                            {3,wire<quint16>(part)},{4,wire<quint16>(chunk.size())+chunk}};
   if(args.contains("--predicted"))fields[0x10]=wire<quint32>(0);
   auto result=loc.request(args.contains("--predicted")?0x35:0xa7,fields);
   auto ack=result.value(0x10);
   if(ack.size()!=2||qFromLittleEndian<quint16>(ack.constData())!=part)
    throw std::runtime_error("Assistance part acknowledgement mismatch");
  }
  emitJson({{"event","assistance-orbits"},{"accepted",true},{"bytes",data.size()},{"parts",parts}});
 }
 try{auto valid=loc.request(0x37);auto info=valid.value(0x10);if(info.size()==10)emitJson({{"event","assistance-validity"},{"startUtcSeconds",double(qFromLittleEndian<quint64>(info.constData()))},{"durationHours",qFromLittleEndian<quint16>(info.constData()+8)}});}catch(const std::exception &e){emitJson({{"event","assistance-validity"},{"error",e.what()}});}
 return 0;
 }catch(const std::exception &e){emitJson({{"event","assistance-error"},{"error",e.what()}});return 1;}}

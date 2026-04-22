/* =========================================================================
 * cassmac_contention_1500.cc  –  CASSMAC Suite | Metric: Contention Rate
 * Node count hardcoded: 1500
 *
 * Implements the theoretical model:
 * - Phase 1: Channel observation with exponential decay weights
 * - Phase 2: Variance-driven dynamic smoothing (Beta adaptation)
 * - Phase 3: Four-state classification with single-tier hysteresis
 * - Phase 4: State-dependent adaptive duty cycling & battery override
 * - Phase 5: Uniform random wake-up jitter to prevent synchronized collisions
 * =========================================================================
 */

#include "ns3/core-module.h"
#include "ns3/network-module.h"
#include "ns3/internet-module.h"
#include "ns3/mobility-module.h"
#include "ns3/wifi-module.h"
#include "ns3/energy-module.h"
#include "ns3/flow-monitor-module.h"
#include "ns3/applications-module.h"
#include "ns3/netanim-module.h"
#include "ns3/nix-vector-helper.h"

#include <iostream>
#include <fstream>
#include <deque>
#include <vector>
#include <cmath>
#include <algorithm>

using namespace ns3;
using namespace ns3::energy;

NS_LOG_COMPONENT_DEFINE("CassmacSim_contention_1500");

// Simulation Constants
static const double SIMTM = 30.0;
static const double WARM  = 0.5;
static const double INITJ = 100.0;
static const uint32_t PSIZ = 128;
static const double MSLOT = 0.02;
static const int QMAX = 50;
static const int WIN = 15;

// CC2420 Radio Power Model
static const double PTX   = 17.4e-3 * 3.3;
static const double PIDLE = 5.6e-3 * 3.3;
static const double PSLP  = 0.015e-3 * 3.3;

// Protocol Weights & Thresholds
static const double W1 = 0.35, W2 = 0.30, W3 = 0.20, W4 = 0.15;
static const double TH1 = 0.25, TH2 = 0.50, TH3 = 0.75, HYS = 0.05;
static const double DCMIN = 0.10, DCMAX = 0.90, ALPHA_DC = 0.05;

class SensorApp : public Application {
public:
    static TypeId GetTypeId(void) {
        static TypeId tid = TypeId("ns3::SensorApp_contention_1500")
            .SetParent<Application>()
            .SetGroupName("Applications")
            .AddConstructor<SensorApp>();
        return tid;
    }

    SensorApp() { m_uv = CreateObject<UniformRandomVariable>(); }
    ~SensorApp() override = default;

    void Setup(Ptr<Socket> socket, Address sinkAddr, std::string proto, Ptr<WifiPhy> phy) {
        m_socket = socket; m_sinkAddr = sinkAddr; m_proto = proto; m_phy = phy;
        m_dc = 0.30; m_energy = INITJ; m_state = 1;
        m_C = m_Cprev = 0.0; m_beta = 0.70; m_awake = true;
    }

    double GetDC()         const { return m_dc; }
    double GetScore()      const { return m_C; }
    double GetEnergy()     const { return m_energy; }
    int    GetState()      const { return m_state; }
    int    GetQueue()      const { return m_qLen; }
    double GetESR()        const { return (PTX * SIMTM > 0) ? 1.0 - (m_eConsumed / (PTX * SIMTM)) : 0.0; }
    uint32_t GetCollisions() const { return m_collCnt; }

protected:
    void StartApplication() override {
        m_socket->Connect(m_sinkAddr);
        m_socket->SetRecvCallback(MakeNullCallback<void, Ptr<Socket>>());
        double jitter = m_uv->GetValue(0.0, MSLOT * 0.5);
        Simulator::Schedule(Seconds(WARM + jitter), &SensorApp::MacSlot, this);
    }
    void StopApplication() override {
        if (m_slotEvent.IsPending()) m_slotEvent.Cancel();
        if (m_socket) m_socket->Close();
    }

private:
    void MacSlot() {
        if (Simulator::Now().GetSeconds() >= SIMTM) return;
        Push(m_busyW, (m_qLen > QMAX / 3) ? 1 : 0);
        Push(m_collW, (m_collCnt > m_prevColl) ? 1 : 0);
        Push(m_retxW, (m_retxCnt > m_prevRetx) ? 1 : 0);
        m_prevColl = m_collCnt; m_prevRetx = m_retxCnt;
        if (m_proto == "CASSMAC")      RunCassmac();
        else if (m_proto == "AlwaysOn") RunAlwaysOn();
        else RunFixed(m_proto == "SMAC" ? 0.10 : (m_proto == "BMAC" ? 0.20 : 0.15));
        m_slotEvent = Simulator::Schedule(Seconds(MSLOT), &SensorApp::MacSlot, this);
    }

    void RunCassmac() {
        double b_num = 0, b_den = 0; int idx = 0;
        for (auto it = m_busyW.rbegin(); it != m_busyW.rend(); ++it, ++idx) {
            double w = exp(-0.1 * idx);
            b_num += w * (*it); b_den += w;
        }
        double b  = (b_den > 0) ? b_num / b_den : 0.0;
        double pc = Mean(m_collW);
        double qh = std::min(1.0, (double)m_qLen / QMAX);
        double r  = Mean(m_retxW);

        double raw = W1*b + W2*pc + W3*qh + W4*r;
        Push(m_scoreW, raw);
        double meanC = MeanD(m_scoreW);
        double varC  = 0;
        for (double v : m_scoreW) varC += (v - meanC)*(v - meanC);
        if (!m_scoreW.empty()) varC /= m_scoreW.size();

        if (varC > 0.05) m_beta = std::max(0.30, m_beta - 0.05);
        else             m_beta = 0.70;

        double C = m_beta * raw + (1.0 - m_beta) * m_Cprev;
        C = std::max(0.0, std::min(1.0, C));
        m_Cprev = m_C = C;

        int proposed = m_state;
        if      (m_state == 1 && C >= TH1 + HYS) proposed = 2;
        else if (m_state == 2 && C >= TH2 + HYS) proposed = 3;
        else if (m_state == 3 && C >= TH3 + HYS) proposed = 4;
        else if (m_state == 4 && C <  TH3 - HYS) proposed = 3;
        else if (m_state == 3 && C <  TH2 - HYS) proposed = 2;
        else if (m_state == 2 && C <  TH1 - HYS) proposed = 1;
        m_state = proposed;

        int delta = (m_state == 1) ? -1 : (m_state == 2) ? 0 : (m_state == 3) ? 1 : 2;
        double dc = m_dc + ALPHA_DC * delta;
        if (m_energy < 0.15 * INITJ) dc -= ALPHA_DC;
        m_dc = std::max(DCMIN, std::min(DCMAX, dc));

        double max_delta = (m_state == 1) ? 0.0 : (m_state == 2) ? 0.005 : (m_state == 3) ? 0.010 : 0.020;
        double offset    = m_uv->GetValue(0.0, max_delta);
        ExecuteCycle(m_dc, offset);
    }

    void RunFixed(double dc)    { m_dc = dc; ExecuteCycle(dc, 0.0); }
    void RunAlwaysOn()          { m_dc = 1.0; m_state = 0; m_awake = true; TrySend(); Drain(PIDLE * MSLOT); }

    void ExecuteCycle(double dc, double wakeOffset) {
        double Ton  = dc * MSLOT;
        double Toff = (1.0 - dc) * MSLOT;
        Simulator::Schedule(Seconds(wakeOffset),        &SensorApp::WakeUp,  this);
        Simulator::Schedule(Seconds(wakeOffset),        &SensorApp::TrySend, this);
        Simulator::Schedule(Seconds(wakeOffset + Ton),  &SensorApp::GoSleep, this);
        Drain(PTX * Ton + PSLP * Toff);
    }

    void WakeUp()  { m_awake = true; }
    void GoSleep() { m_awake = false; }

    void TrySend() {
        if (!m_awake || m_energy <= 0.0) return;
        if (m_uv->GetValue(0.0, 1.0) < 0.02) { if (m_qLen < QMAX) m_qLen++; }
        if (m_qLen > 0) {
            double bo = m_uv->GetValue(0.0, m_CW * 0.0005);
            Simulator::Schedule(Seconds(bo), &SensorApp::DoSend, this);
        }
    }
    void DoSend() {
        if (!m_awake || m_energy <= 0.0 || m_qLen == 0) return;
        Ptr<Packet> pkt = Create<Packet>(PSIZ);
        m_socket->Send(pkt);
        m_txCnt++; m_qLen--;
    }

    void Push(std::deque<int>& w, int v)       { w.push_back(v); if(w.size()>WIN) w.pop_front(); }
    void Push(std::deque<double>& w, double v) { w.push_back(v); if(w.size()>10)  w.pop_front(); }
    double Mean(const std::deque<int>& w)    { if(w.empty()) return 0; double s=0; for(int x:w) s+=x;    return s/w.size(); }
    double MeanD(const std::deque<double>& w){ if(w.empty()) return 0; double s=0; for(double x:w) s+=x; return s/w.size(); }
    void Drain(double j) { m_energy = std::max(0.0, m_energy - j); m_eConsumed += j; }

    Ptr<Socket> m_socket; Address m_sinkAddr; std::string m_proto; Ptr<WifiPhy> m_phy;
    Ptr<UniformRandomVariable> m_uv;
    double m_dc, m_C, m_Cprev, m_beta, m_energy, m_eConsumed=0.0;
    int m_state, m_qLen=0, m_CW=16; bool m_awake;
    uint32_t m_txCnt=0, m_collCnt=0, m_retxCnt=0, m_prevColl=0, m_prevRetx=0;
    std::deque<int> m_busyW, m_collW, m_retxW; std::deque<double> m_scoreW;
    EventId m_slotEvent;
};
NS_OBJECT_ENSURE_REGISTERED(SensorApp);

class SinkApp : public Application {
public:
    static TypeId GetTypeId() {
        static TypeId tid = TypeId("ns3::SinkApp_contention_1500")
            .SetParent<Application>().SetGroupName("Applications").AddConstructor<SinkApp>();
        return tid;
    }
    void Setup(Ptr<Socket> s) { m_socket = s; }
    uint32_t RxCount() const { return m_rxCnt; }
protected:
    void StartApplication() override { m_socket->SetRecvCallback(MakeCallback(&SinkApp::OnRecv, this)); }
private:
    void OnRecv(Ptr<Socket> s) { Ptr<Packet> p; while((p=s->Recv())) { m_rxCnt++; totalDelay+=Simulator::Now().GetSeconds(); } }
    Ptr<Socket> m_socket; uint32_t m_rxCnt=0; double totalDelay=0.0;
};
NS_OBJECT_ENSURE_REGISTERED(SinkApp);

std::vector<Ptr<SensorApp>> g_sensorApps;
std::string g_tsFile;

void RecordMetrics() {
    if (Simulator::Now().GetSeconds() >= SIMTM) return;
    double avgDC=0, avgScore=0, avgEnergy=0, avgQueue=0, avgESR=0;
    int s1=0, s2=0, s3=0, s4=0;
    for (auto& a : g_sensorApps) {
        avgDC += a->GetDC(); avgScore += a->GetScore(); avgEnergy += a->GetEnergy();
        avgQueue += a->GetQueue(); avgESR += a->GetESR();
        int st = a->GetState();
        if(st==1) s1++; else if(st==2) s2++; else if(st==3) s3++; else s4++;
    }
    int N = (int)g_sensorApps.size();
    if (N > 0) { avgDC/=N; avgScore/=N; avgEnergy/=N; avgQueue/=N; avgESR/=N; }
    std::ofstream ts(g_tsFile, std::ios::app);
    ts << Simulator::Now().GetSeconds() << "," << avgDC << "," << avgScore << ","
       << avgEnergy << "," << avgQueue << "," << avgESR << ","
       << (double)s1/N << "," << (double)s2/N << "," << (double)s3/N << "," << (double)s4/N << "\n";
    ts.close();
    Simulator::Schedule(Seconds(1.0), &RecordMetrics);
}

int main(int argc, char *argv[]) {
    std::string protocol = "CASSMAC";
    uint32_t nNodes = 1500;          // <-- hardcoded default for this file
    uint32_t seed   = 1;
    std::string outFile = "contention_results.csv";
    bool doAnim = false;

    CommandLine cmd(__FILE__);
    cmd.AddValue("protocol", "Protocol name", protocol);
    cmd.AddValue("nNodes",   "Number of sensor nodes (default 1500)", nNodes);
    cmd.AddValue("seed",     "RNG seed", seed);
    cmd.AddValue("output",   "Output CSV file", outFile);
    cmd.AddValue("netanim",  "Enable NetAnim (1/0)", doAnim);
    cmd.Parse(argc, argv);

    RngSeedManager::SetSeed(seed * 100 + nNodes);
    RngSeedManager::SetRun(seed);

    NodeContainer sensors, sinkNode;
    sensors.Create(nNodes); sinkNode.Create(1);
    NodeContainer all(sensors, sinkNode);

    MobilityHelper mob;
    mob.SetPositionAllocator("ns3::RandomRectanglePositionAllocator",
        "X", StringValue("ns3::UniformRandomVariable[Min=0|Max=500]"),
        "Y", StringValue("ns3::UniformRandomVariable[Min=0|Max=500]"));
    mob.SetMobilityModel("ns3::ConstantPositionMobilityModel");
    mob.Install(sensors);
    Ptr<ListPositionAllocator> sinkPos = CreateObject<ListPositionAllocator>();
    sinkPos->Add(Vector(250.0, 250.0, 0.0));
    mob.SetPositionAllocator(sinkPos); mob.Install(sinkNode);

    WifiHelper wifi;
    wifi.SetStandard(WIFI_STANDARD_80211b);
    wifi.SetRemoteStationManager("ns3::ConstantRateWifiManager",
        "DataMode",       StringValue("DsssRate11Mbps"),
        "ControlMode",    StringValue("DsssRate1Mbps"),
        "RtsCtsThreshold", UintegerValue(0));
    WifiMacHelper mac; mac.SetType("ns3::AdhocWifiMac");
    YansWifiChannelHelper channel;
    channel.SetPropagationDelay("ns3::ConstantSpeedPropagationDelayModel");
    channel.AddPropagationLoss("ns3::RangePropagationLossModel", "MaxRange", DoubleValue(1000.0));
    YansWifiPhyHelper phy; phy.SetChannel(channel.Create());
    NetDeviceContainer devs = wifi.Install(phy, mac, all);

    Ipv4NixVectorHelper nixRouting;
    InternetStackHelper inet;
    inet.SetRoutingHelper(nixRouting);
    inet.Install(all);

    Ipv4AddressHelper ipv4; ipv4.SetBase("10.1.0.0", "255.255.0.0");
    Ipv4InterfaceContainer ifaces = ipv4.Assign(devs);
    InetSocketAddress sinkAddr(ifaces.GetAddress(nNodes), 9);

    g_sensorApps.clear();
    for (uint32_t i = 0; i < nNodes; ++i) {
        Ptr<Socket> sock = Socket::CreateSocket(sensors.Get(i), UdpSocketFactory::GetTypeId());
        Ptr<SensorApp> app = CreateObject<SensorApp>();
        app->Setup(sock, sinkAddr, protocol, devs.Get(i)->GetObject<WifiNetDevice>()->GetPhy());
        sensors.Get(i)->AddApplication(app);
        app->SetStartTime(Seconds(0.0)); app->SetStopTime(Seconds(SIMTM));
        g_sensorApps.push_back(app);
    }

    Ptr<SinkApp> sinkApp  = CreateObject<SinkApp>();
    Ptr<Socket>  sinkSock = Socket::CreateSocket(sinkNode.Get(0), UdpSocketFactory::GetTypeId());
    sinkSock->Bind(sinkAddr); sinkApp->Setup(sinkSock);
    sinkNode.Get(0)->AddApplication(sinkApp);
    sinkApp->SetStartTime(Seconds(0.0)); sinkApp->SetStopTime(Seconds(SIMTM));

    FlowMonitorHelper fmHelper; Ptr<FlowMonitor> monitor = fmHelper.InstallAll();

    // Timeseries recording: CASSMAC only, seed == 1
    if (protocol == "CASSMAC" && seed == 1) {
        g_tsFile = "contention_ts_n" + std::to_string(nNodes) + ".csv";
        std::ofstream ts(g_tsFile);
        ts << "time,dc,score,energy,queue,esr,s1,s2,s3,s4\n"; ts.close();
        Simulator::Schedule(Seconds(1.0), &RecordMetrics);
    }

    AnimationInterface* anim = nullptr;
    if (doAnim) {
        anim = new AnimationInterface("netanim_contention_n1500_" + protocol + ".xml");
        for (uint32_t i = 0; i < nNodes; ++i) anim->UpdateNodeColor(sensors.Get(i), 0, 0, 255);
        anim->UpdateNodeColor(sinkNode.Get(0), 255, 0, 0);
        anim->EnablePacketMetadata(true);
    }

    Simulator::Stop(Seconds(SIMTM + 0.1));
    Simulator::Run();
    if (anim) { delete anim; }

    // ── Compute metrics ────────────────────────────────────────────────────
    auto stats = monitor->GetFlowStats();
    uint64_t tx = 0, rx = 0; double delaySum = 0;
    for (auto& kv : stats) {
        tx += kv.second.txPackets;
        rx += kv.second.rxPackets;
        if (kv.second.rxPackets > 0) delaySum += kv.second.delaySum.GetSeconds();
    }
    uint64_t lost      = tx - rx;
    double   collSum   = (double)lost;
    double   pdr       = (tx > 0) ? 100.0 * rx / tx : 0.0;
    double   throughput= (rx * PSIZ * 8.0) / (SIMTM - WARM) / 1000.0;
    double   delay_ms  = (rx > 0) ? (delaySum / rx) * 1000.0 : 0.0;

    double eSum = 0;
    for (auto& a : g_sensorApps) eSum += (INITJ - a->GetEnergy());
    double avgE    = eSum / nNodes;
    double lifetime= (avgE > 0) ? INITJ / (avgE / SIMTM) : 99999.0;
    double contention = (tx > 0) ? 100.0 * lost / tx : 0.0;

    // ── Console summary (all 6 metrics + packet stats) ──────────────────────
    std::cout << "\n[Contention Rate] proto=" << protocol
              << "  nodes=" << nNodes << "  seed=" << seed << "\n";
    std::cout << "  Throughput : " << throughput   << " kbps\n";
    std::cout << "  PDR        : " << pdr          << " %\n";
    std::cout << "  Delay      : " << delay_ms     << " ms\n";
    std::cout << "  Avg Energy : " << avgE         << " J\n";
    std::cout << "  Lifetime   : " << lifetime     << " s\n";
    std::cout << "  Contention : " << contention   << " %\n";
    std::cout << "  TX=" << tx << "  RX=" << rx
              << "  Lost=" << lost << "  Collisions=" << collSum << "\n\n";

    // ── CSV output ──────────────────────────────────────────────────────────
    bool header = !std::ifstream(outFile).good();
    std::ofstream csv(outFile, std::ios::app);
    if (header) csv << "protocol,nNodes,seed,throughput_kbps,pdr_pct,delay_ms,"
                       "avgenergy_j,lifetime_s,contentionrate_pct,"
                       "tx_packets,rx_packets,lost_packets,mac_collisions\n";
    csv << protocol << "," << nNodes << "," << seed << ","
        << throughput  << "," << pdr      << "," << delay_ms  << ","
        << avgE        << "," << lifetime << "," << contention << ","
        << tx << "," << rx << "," << lost << "," << collSum  << "\n";

    Simulator::Destroy();
    return 0;
}

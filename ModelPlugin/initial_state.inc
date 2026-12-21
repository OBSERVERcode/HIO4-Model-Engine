struct InitialName {
    bool prefilled{},bound{},done{};
    pickname::Track native{};
    void cancel(){done=true;native.clear();}
};
struct AirName {
    const Group* group{};
    const Pair* card{};
    uint64_t started{};
    pickname::Track text{},previous{};
    bool verified{};
};

struct SameRole {
    const Group* group{};
    const Pair* card{};
    pickname::Track native{},text{};
    bool needIcon{};
};

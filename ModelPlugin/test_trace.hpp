// The original flow test runs before diagnostics are added. Keep it independent
// of the game logger. This header is never included in the DLL build.
namespace trace {
    inline void verified(const auto&...) {}
}

#pragma once

// GL resources belong to the first context used for rendering. If it changes,
// stop the optional overlay for this process rather than reuse stale names.
template<class Context> class OverlayContextGuard {
public:
    bool accept(Context current) {
        if (disabled_ || !current) return false;
        if (!context_) context_ = current;
        if (context_ != current) { disabled_ = true; return false; }
        return true;
    }
private:
    Context context_ = nullptr;
    bool disabled_ = false;
};

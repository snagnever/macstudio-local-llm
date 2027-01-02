// The part of Splash's metal/MetalBackend.hpp that runtime/ane/Program.mm uses, without the GPU engine behind it.
#pragma once

#import <Metal/Metal.h>

#include <cstdint>
#include <memory>

namespace splash::metal {

class MetalBuffer final {
public:
  MetalBuffer() = default;
  MetalBuffer(void *data, uint64_t size, std::shared_ptr<void> owner) : data_(data), size_(size), owner_(std::move(owner)) {}
  [[nodiscard]] void *contents() const noexcept { return data_; }
  [[nodiscard]] uint64_t sizeBytes() const noexcept { return size_; }

private:
  void *data_ = nullptr;
  uint64_t size_ = 0;
  std::shared_ptr<void> owner_;
};

class SharedEvent final {
public:
  explicit SharedEvent(id<MTLSharedEvent> event) : event_(event) {}
  [[nodiscard]] void *nativeHandle() const noexcept { return (__bridge void *)event_; }
  void signal(uint64_t value) const { event_.signaledValue = value; }

private:
  id<MTLSharedEvent> event_;
};

class MetalBackend final {
public:
  MetalBuffer wrapSharedMemory(void *data, uint64_t size, std::shared_ptr<void> owner, const char *) const {
    return {data, size, std::move(owner)};
  }
  SharedEvent newSharedEvent() const { return SharedEvent([device_ newSharedEvent]); }

private:
  id<MTLDevice> device_ = MTLCreateSystemDefaultDevice();
};

} // namespace splash::metal

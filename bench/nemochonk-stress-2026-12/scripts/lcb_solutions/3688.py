class Solution:
    def maxSubarraySum(self, nums: List[int]) -> int:
        best = max(nums)
        if best <= 0:
            return best
        # low: the least sum to take off the prefix, with all copies of one negative number removed or with none.
        prefix = plain = low = 0
        removed, seen = {}, {}
        for x in nums:
            prefix += x
            best = max(best, prefix - low)
            if x < 0:
                # The start is before the first removed copy: at the least prefix until now, or at an earlier one.
                seen[x] = seen.get(x, 0) + 1
                removed[x] = min(removed.get(x, 0), plain) + x
                low = min(low, removed[x], seen[x] * x)
            plain = min(plain, prefix)
            low = min(low, plain)
        return best

package catalog

// Empty represents known absence only. Never encode read failures as absence.
// Reject disagreement even when an Android implementation would take the first.
func suffix(values [4]string) string {
	chosen := ""
	for _, v := range values {
		if v == "" {
			continue
		}
		if (v != "_a" && v != "_b") || (chosen != "" && chosen != v) {
			return ""
		}
		chosen = v
	}
	return chosen
}

// Project compares a hypothetical single nonlogical vendor entry and five
// fixed AVB stems against detached template labels. Inputs in order are
// DT property, boot property, bootconfig and command line. Each output
// bit j denotes name membership in template group j, regardless of size.
// True means the comparison ran. No mask establishes recovery or validity.
func Project(groups [6]Summary, values [4]string) ([5]byte, bool) {
	var masks [5]byte
	s := suffix(values)
	if s == "" {
		return masks, false
	}
	for j, g := range groups {
		if g.Labels == nil {
			return [5]byte{}, false
		}
		for i, name := range [...]string{"vbmeta", "boot", "system", "vendor", "dtbo"} {
			if _, exists := g.Labels[name+s]; exists {
				masks[i] |= 1 << j
			}
		}
	}
	return masks, true
}

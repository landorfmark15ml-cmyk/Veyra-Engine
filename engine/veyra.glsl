// Veyra SDR shoulder. Preserve linear midtones and ease highlights toward white.
vec3 tonemap_veyra(vec3 color) {
	float peak = max(max(color.r, color.g), color.b);
	if (peak <= 0.65) {
		return color;
	}
	float tail = peak - 0.65;
	float mapped = 0.65 + 0.35 * (tail / (tail + 0.35));
	vec3 scaled = color * (mapped / peak);
	return mix(scaled, vec3(mapped), 0.2 * smoothstep(1.5, 6.0, peak));
}


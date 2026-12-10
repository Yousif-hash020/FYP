function _mergeNamespaces(c, F) {
	return F.forEach(function(F) {
		F && typeof F != "string" && !Array.isArray(F) && Object.keys(F).forEach(function(I) {
			if (I !== "default" && !(I in c)) {
				var L = Object.getOwnPropertyDescriptor(F, I);
				Object.defineProperty(c, I, L.get ? L : {
					enumerable: !0,
					get: function() {
						return F[I];
					}
				});
			}
		});
	}), Object.freeze(c);
}
var e = Object.defineProperty, h = (c, I, L) => I in c ? e(c, I, {
	enumerable: !0,
	configurable: !0,
	writable: !0,
	value: L
}) : c[I] = L, o = (c, F, L) => h(c, typeof F == "symbol" ? F : F + "", L), _ = class {
	constructor() {
		o(this, "_locking"), o(this, "_locks"), this._locking = Promise.resolve(), this._locks = 0;
	}
	isLocked() {
		return this._locks > 0;
	}
	lock() {
		this._locks += 1;
		let c, F = new Promise((F) => c = () => {
			--this._locks, F();
		}), I = this._locking.then(() => c);
		return this._locking = this._locking.then(() => F), I;
	}
};
function assert(c, F) {
	if (!c) throw Error(F);
}
var FLOAT32_MAX = 34028234663852886e22, FLOAT32_MIN = -34028234663852886e22, UINT32_MAX = 4294967295, INT32_MAX = 2147483647, INT32_MIN = -2147483648;
function assertInt32(c) {
	if (typeof c != "number") throw Error("invalid int 32: " + typeof c);
	if (!Number.isInteger(c) || c > INT32_MAX || c < INT32_MIN) throw Error("invalid int 32: " + c);
}
function assertUInt32(c) {
	if (typeof c != "number") throw Error("invalid uint 32: " + typeof c);
	if (!Number.isInteger(c) || c > UINT32_MAX || c < 0) throw Error("invalid uint 32: " + c);
}
function assertFloat32(c) {
	if (typeof c != "number") throw Error("invalid float 32: " + typeof c);
	if (Number.isFinite(c) && (c > FLOAT32_MAX || c < FLOAT32_MIN)) throw Error("invalid float 32: " + c);
}
var enumTypeSymbol = Symbol("@bufbuild/protobuf/enum-type");
function getEnumType(c) {
	let F = c[enumTypeSymbol];
	return assert(F, "missing enum type on enum object"), F;
}
function setEnumType(c, F, I, L) {
	c[enumTypeSymbol] = makeEnumType(F, I.map((F) => ({
		no: F.no,
		name: F.name,
		localName: c[F.no]
	})));
}
function makeEnumType(c, F, I) {
	let L = Object.create(null), R = Object.create(null), z = [];
	for (let c of F) {
		let F = normalizeEnumValue(c);
		z.push(F), L[c.name] = F, R[c.no] = F;
	}
	return {
		typeName: c,
		values: z,
		findName(c) {
			return L[c];
		},
		findNumber(c) {
			return R[c];
		}
	};
}
function makeEnum(c, F, I) {
	let L = {};
	for (let c of F) {
		let F = normalizeEnumValue(c);
		L[F.localName] = F.no, L[F.no] = F.localName;
	}
	return setEnumType(L, c, F), L;
}
function normalizeEnumValue(c) {
	return "localName" in c ? c : Object.assign(Object.assign({}, c), { localName: c.name });
}
var Message = class {
	equals(c) {
		return this.getType().runtime.util.equals(this.getType(), this, c);
	}
	clone() {
		return this.getType().runtime.util.clone(this);
	}
	fromBinary(c, F) {
		let I = this.getType().runtime.bin, L = I.makeReadOptions(F);
		return I.readMessage(this, L.readerFactory(c), c.byteLength, L), this;
	}
	fromJson(c, F) {
		let I = this.getType(), L = I.runtime.json, R = L.makeReadOptions(F);
		return L.readMessage(I, c, R, this), this;
	}
	fromJsonString(c, F) {
		let I;
		try {
			I = JSON.parse(c);
		} catch (c) {
			throw Error(`cannot decode ${this.getType().typeName} from JSON: ${c instanceof Error ? c.message : String(c)}`);
		}
		return this.fromJson(I, F);
	}
	toBinary(c) {
		let F = this.getType().runtime.bin, I = F.makeWriteOptions(c), L = I.writerFactory();
		return F.writeMessage(this, L, I), L.finish();
	}
	toJson(c) {
		let F = this.getType().runtime.json, I = F.makeWriteOptions(c);
		return F.writeMessage(this, I);
	}
	toJsonString(c) {
		let F = this.toJson(c);
		return JSON.stringify(F, null, c?.prettySpaces ?? 0);
	}
	toJSON() {
		return this.toJson({ emitDefaultValues: !0 });
	}
	getType() {
		return Object.getPrototypeOf(this).constructor;
	}
};
function makeMessageType(c, F, I, L) {
	let R = L?.localName ?? F.substring(F.lastIndexOf(".") + 1), z = { [R]: function(F) {
		c.util.initFields(this), c.util.initPartial(F, this);
	} }[R];
	return Object.setPrototypeOf(z.prototype, new Message()), Object.assign(z, {
		runtime: c,
		typeName: F,
		fields: c.util.newFieldList(I),
		fromBinary(c, F) {
			return new z().fromBinary(c, F);
		},
		fromJson(c, F) {
			return new z().fromJson(c, F);
		},
		fromJsonString(c, F) {
			return new z().fromJsonString(c, F);
		},
		equals(F, I) {
			return c.util.equals(z, F, I);
		}
	}), z;
}
function varint64read() {
	let c = 0, F = 0;
	for (let I = 0; I < 28; I += 7) {
		let L = this.buf[this.pos++];
		if (c |= (L & 127) << I, !(L & 128)) return this.assertBounds(), [c, F];
	}
	let I = this.buf[this.pos++];
	if (c |= (I & 15) << 28, F = (I & 112) >> 4, !(I & 128)) return this.assertBounds(), [c, F];
	for (let I = 3; I <= 31; I += 7) {
		let L = this.buf[this.pos++];
		if (F |= (L & 127) << I, !(L & 128)) return this.assertBounds(), [c, F];
	}
	throw Error("invalid varint");
}
function varint64write(c, F, I) {
	for (let L = 0; L < 28; L += 7) {
		let R = c >>> L, z = !(!(R >>> 7) && F == 0), B = (z ? R | 128 : R) & 255;
		if (I.push(B), !z) return;
	}
	let L = c >>> 28 & 15 | (F & 7) << 4, R = !!(F >> 3);
	if (I.push((R ? L | 128 : L) & 255), R) {
		for (let c = 3; c < 31; c += 7) {
			let L = F >>> c, R = !!(L >>> 7), z = (R ? L | 128 : L) & 255;
			if (I.push(z), !R) return;
		}
		I.push(F >>> 31 & 1);
	}
}
var TWO_PWR_32_DBL = 4294967296;
function int64FromString(c) {
	let F = c[0] === "-";
	F && (c = c.slice(1));
	let I = 1e6, L = 0, R = 0;
	function z(F, z) {
		let B = Number(c.slice(F, z));
		R *= I, L = L * I + B, L >= TWO_PWR_32_DBL && (R += L / TWO_PWR_32_DBL | 0, L %= TWO_PWR_32_DBL);
	}
	return z(-24, -18), z(-18, -12), z(-12, -6), z(-6), F ? negate(L, R) : newBits(L, R);
}
function int64ToString(c, F) {
	let I = newBits(c, F), L = I.hi & 2147483648;
	L && (I = negate(I.lo, I.hi));
	let R = uInt64ToString(I.lo, I.hi);
	return L ? "-" + R : R;
}
function uInt64ToString(c, F) {
	var I = toUnsigned(c, F);
	if (c = I.lo, F = I.hi, F <= 2097151) return String(TWO_PWR_32_DBL * F + c);
	let L = c & 16777215, R = (c >>> 24 | F << 8) & 16777215, z = F >> 16 & 65535, B = L + R * 6777216 + z * 6710656, V = R + z * 8147497, H = z * 2, U = 1e7;
	return B >= U && (V += Math.floor(B / U), B %= U), V >= U && (H += Math.floor(V / U), V %= U), H.toString() + decimalFrom1e7WithLeadingZeros(V) + decimalFrom1e7WithLeadingZeros(B);
}
function toUnsigned(c, F) {
	return {
		lo: c >>> 0,
		hi: F >>> 0
	};
}
function newBits(c, F) {
	return {
		lo: c | 0,
		hi: F | 0
	};
}
function negate(c, F) {
	return F = ~F, c ? c = ~c + 1 : F += 1, newBits(c, F);
}
var decimalFrom1e7WithLeadingZeros = (c) => {
	let F = String(c);
	return "0000000".slice(F.length) + F;
};
function varint32write(c, F) {
	if (c >= 0) {
		for (; c > 127;) F.push(c & 127 | 128), c >>>= 7;
		F.push(c);
	} else {
		for (let I = 0; I < 9; I++) F.push(c & 127 | 128), c >>= 7;
		F.push(1);
	}
}
function varint32read() {
	let c = this.buf[this.pos++], F = c & 127;
	if (!(c & 128) || (c = this.buf[this.pos++], F |= (c & 127) << 7, !(c & 128)) || (c = this.buf[this.pos++], F |= (c & 127) << 14, !(c & 128)) || (c = this.buf[this.pos++], F |= (c & 127) << 21, !(c & 128))) return this.assertBounds(), F;
	c = this.buf[this.pos++], F |= (c & 15) << 28;
	for (let F = 5; c & 128 && F < 10; F++) c = this.buf[this.pos++];
	if (c & 128) throw Error("invalid varint");
	return this.assertBounds(), F >>> 0;
}
function makeInt64Support() {
	let c = /* @__PURE__ */ new DataView(/* @__PURE__ */ new ArrayBuffer(8));
	if (typeof BigInt == "function" && typeof c.getBigInt64 == "function" && typeof c.getBigUint64 == "function" && typeof c.setBigInt64 == "function" && typeof c.setBigUint64 == "function" && (typeof process != "object" || typeof process.env != "object" || process.env.BUF_BIGINT_DISABLE !== "1")) {
		let F = BigInt("-9223372036854775808"), I = BigInt("9223372036854775807"), L = BigInt("0"), R = BigInt("18446744073709551615");
		return {
			zero: BigInt(0),
			supported: !0,
			parse(c) {
				let L = typeof c == "bigint" ? c : BigInt(c);
				if (L > I || L < F) throw Error(`int64 invalid: ${c}`);
				return L;
			},
			uParse(c) {
				let F = typeof c == "bigint" ? c : BigInt(c);
				if (F > R || F < L) throw Error(`uint64 invalid: ${c}`);
				return F;
			},
			enc(F) {
				return c.setBigInt64(0, this.parse(F), !0), {
					lo: c.getInt32(0, !0),
					hi: c.getInt32(4, !0)
				};
			},
			uEnc(F) {
				return c.setBigInt64(0, this.uParse(F), !0), {
					lo: c.getInt32(0, !0),
					hi: c.getInt32(4, !0)
				};
			},
			dec(F, I) {
				return c.setInt32(0, F, !0), c.setInt32(4, I, !0), c.getBigInt64(0, !0);
			},
			uDec(F, I) {
				return c.setInt32(0, F, !0), c.setInt32(4, I, !0), c.getBigUint64(0, !0);
			}
		};
	}
	let F = (c) => assert(/^-?[0-9]+$/.test(c), `int64 invalid: ${c}`), I = (c) => assert(/^[0-9]+$/.test(c), `uint64 invalid: ${c}`);
	return {
		zero: "0",
		supported: !1,
		parse(c) {
			return typeof c != "string" && (c = c.toString()), F(c), c;
		},
		uParse(c) {
			return typeof c != "string" && (c = c.toString()), I(c), c;
		},
		enc(c) {
			return typeof c != "string" && (c = c.toString()), F(c), int64FromString(c);
		},
		uEnc(c) {
			return typeof c != "string" && (c = c.toString()), I(c), int64FromString(c);
		},
		dec(c, F) {
			return int64ToString(c, F);
		},
		uDec(c, F) {
			return uInt64ToString(c, F);
		}
	};
}
var protoInt64 = makeInt64Support(), ScalarType;
(function(c) {
	c[c.DOUBLE = 1] = "DOUBLE", c[c.FLOAT = 2] = "FLOAT", c[c.INT64 = 3] = "INT64", c[c.UINT64 = 4] = "UINT64", c[c.INT32 = 5] = "INT32", c[c.FIXED64 = 6] = "FIXED64", c[c.FIXED32 = 7] = "FIXED32", c[c.BOOL = 8] = "BOOL", c[c.STRING = 9] = "STRING", c[c.BYTES = 12] = "BYTES", c[c.UINT32 = 13] = "UINT32", c[c.SFIXED32 = 15] = "SFIXED32", c[c.SFIXED64 = 16] = "SFIXED64", c[c.SINT32 = 17] = "SINT32", c[c.SINT64 = 18] = "SINT64";
})(ScalarType ||= {});
var LongType;
(function(c) {
	c[c.BIGINT = 0] = "BIGINT", c[c.STRING = 1] = "STRING";
})(LongType ||= {});
function scalarEquals(c, F, I) {
	if (F === I) return !0;
	if (c == ScalarType.BYTES) {
		if (!(F instanceof Uint8Array) || !(I instanceof Uint8Array) || F.length !== I.length) return !1;
		for (let c = 0; c < F.length; c++) if (F[c] !== I[c]) return !1;
		return !0;
	}
	switch (c) {
		case ScalarType.UINT64:
		case ScalarType.FIXED64:
		case ScalarType.INT64:
		case ScalarType.SFIXED64:
		case ScalarType.SINT64: return F == I;
	}
	return !1;
}
function scalarZeroValue(c, F) {
	switch (c) {
		case ScalarType.BOOL: return !1;
		case ScalarType.UINT64:
		case ScalarType.FIXED64:
		case ScalarType.INT64:
		case ScalarType.SFIXED64:
		case ScalarType.SINT64: return F == 0 ? protoInt64.zero : "0";
		case ScalarType.DOUBLE:
		case ScalarType.FLOAT: return 0;
		case ScalarType.BYTES: return new Uint8Array();
		case ScalarType.STRING: return "";
		default: return 0;
	}
}
function isScalarZeroValue(c, F) {
	switch (c) {
		case ScalarType.BOOL: return F === !1;
		case ScalarType.STRING: return F === "";
		case ScalarType.BYTES: return F instanceof Uint8Array && !F.byteLength;
		default: return F == 0;
	}
}
function _OverloadYield(c, F) {
	this.v = c, this.k = F;
}
function _arrayLikeToArray(c, F) {
	(F == null || F > c.length) && (F = c.length);
	for (var I = 0, L = Array(F); I < F; I++) L[I] = c[I];
	return L;
}
function _arrayWithHoles(c) {
	if (Array.isArray(c)) return c;
}
function _defineProperty(c, F, I) {
	return (F = _toPropertyKey(F)) in c ? Object.defineProperty(c, F, {
		value: I,
		enumerable: !0,
		configurable: !0,
		writable: !0
	}) : c[F] = I, c;
}
function _iterableToArray(c) {
	if (typeof Symbol < "u" && c[Symbol.iterator] != null || c["@@iterator"] != null) return Array.from(c);
}
function _iterableToArrayLimit(c, F) {
	var I = c == null ? null : typeof Symbol < "u" && c[Symbol.iterator] || c["@@iterator"];
	if (I != null) {
		var L, R, z, B, V = [], H = !0, U = !1;
		try {
			if (z = (I = I.call(c)).next, F === 0) {
				if (Object(I) !== I) return;
				H = !1;
			} else for (; !(H = (L = z.call(I)).done) && (V.push(L.value), V.length !== F); H = !0);
		} catch (c) {
			U = !0, R = c;
		} finally {
			try {
				if (!H && I.return != null && (B = I.return(), Object(B) !== B)) return;
			} finally {
				if (U) throw R;
			}
		}
		return V;
	}
}
function _nonIterableRest() {
	throw TypeError("Invalid attempt to destructure non-iterable instance.\nIn order to be iterable, non-array objects must have a [Symbol.iterator]() method.");
}
function ownKeys(c, F) {
	var I = Object.keys(c);
	if (Object.getOwnPropertySymbols) {
		var L = Object.getOwnPropertySymbols(c);
		F && (L = L.filter(function(F) {
			return Object.getOwnPropertyDescriptor(c, F).enumerable;
		})), I.push.apply(I, L);
	}
	return I;
}
function _objectSpread2(c) {
	for (var F = 1; F < arguments.length; F++) {
		var I = arguments[F] == null ? {} : arguments[F];
		F % 2 ? ownKeys(Object(I), !0).forEach(function(F) {
			_defineProperty(c, F, I[F]);
		}) : Object.getOwnPropertyDescriptors ? Object.defineProperties(c, Object.getOwnPropertyDescriptors(I)) : ownKeys(Object(I)).forEach(function(F) {
			Object.defineProperty(c, F, Object.getOwnPropertyDescriptor(I, F));
		});
	}
	return c;
}
function _objectWithoutProperties(c, F) {
	if (c == null) return {};
	var I, L, R = _objectWithoutPropertiesLoose(c, F);
	if (Object.getOwnPropertySymbols) {
		var z = Object.getOwnPropertySymbols(c);
		for (L = 0; L < z.length; L++) I = z[L], F.indexOf(I) === -1 && {}.propertyIsEnumerable.call(c, I) && (R[I] = c[I]);
	}
	return R;
}
function _objectWithoutPropertiesLoose(c, F) {
	if (c == null) return {};
	var I = {};
	for (var L in c) if ({}.hasOwnProperty.call(c, L)) {
		if (F.indexOf(L) !== -1) continue;
		I[L] = c[L];
	}
	return I;
}
function _slicedToArray(c, F) {
	return _arrayWithHoles(c) || _iterableToArrayLimit(c, F) || _unsupportedIterableToArray(c, F) || _nonIterableRest();
}
function _toArray(c) {
	return _arrayWithHoles(c) || _iterableToArray(c) || _unsupportedIterableToArray(c) || _nonIterableRest();
}
function _toPrimitive(c, F) {
	if (typeof c != "object" || !c) return c;
	var I = c[Symbol.toPrimitive];
	if (I !== void 0) {
		var L = I.call(c, F);
		if (typeof L != "object") return L;
		throw TypeError("@@toPrimitive must return a primitive value.");
	}
	return (F === "string" ? String : Number)(c);
}
function _toPropertyKey(c) {
	var F = _toPrimitive(c, "string");
	return typeof F == "symbol" ? F : F + "";
}
function _unsupportedIterableToArray(c, F) {
	if (c) {
		if (typeof c == "string") return _arrayLikeToArray(c, F);
		var I = {}.toString.call(c).slice(8, -1);
		return I === "Object" && c.constructor && (I = c.constructor.name), I === "Map" || I === "Set" ? Array.from(c) : I === "Arguments" || /^(?:Ui|I)nt(?:8|16|32)(?:Clamped)?Array$/.test(I) ? _arrayLikeToArray(c, F) : void 0;
	}
}
function _wrapAsyncGenerator(c) {
	return function() {
		return new AsyncGenerator(c.apply(this, arguments));
	};
}
function AsyncGenerator(c) {
	var F, I;
	function L(F, I) {
		try {
			var z = c[F](I), B = z.value, V = B instanceof _OverloadYield;
			Promise.resolve(V ? B.v : B).then(function(I) {
				if (V) {
					var H = F === "return" && B.k ? F : "next";
					if (!B.k || I.done) return L(H, I);
					I = c[H](I).value;
				}
				R(!!z.done, I);
			}, function(c) {
				L("throw", c);
			});
		} catch (c) {
			R(2, c);
		}
	}
	function R(c, R) {
		c === 2 ? F.reject(R) : F.resolve({
			value: R,
			done: c
		}), (F = F.next) ? L(F.key, F.arg) : I = null;
	}
	this._invoke = function(c, R) {
		return new Promise(function(z, B) {
			var V = {
				key: c,
				arg: R,
				resolve: z,
				reject: B,
				next: null
			};
			I ? I = I.next = V : (F = I = V, L(c, R));
		});
	}, typeof c.return != "function" && (this.return = void 0);
}
AsyncGenerator.prototype[typeof Symbol == "function" && Symbol.asyncIterator || "@@asyncIterator"] = function() {
	return this;
}, AsyncGenerator.prototype.next = function(c) {
	return this._invoke("next", c);
}, AsyncGenerator.prototype.throw = function(c) {
	return this._invoke("throw", c);
}, AsyncGenerator.prototype.return = function(c) {
	return this._invoke("return", c);
};
var WireType;
(function(c) {
	c[c.Varint = 0] = "Varint", c[c.Bit64 = 1] = "Bit64", c[c.LengthDelimited = 2] = "LengthDelimited", c[c.StartGroup = 3] = "StartGroup", c[c.EndGroup = 4] = "EndGroup", c[c.Bit32 = 5] = "Bit32";
})(WireType ||= {});
var BinaryWriter = class {
	constructor(c) {
		this.stack = [], this.textEncoder = c ?? new TextEncoder(), this.chunks = [], this.buf = [];
	}
	finish() {
		this.chunks.push(new Uint8Array(this.buf));
		let c = 0;
		for (let F = 0; F < this.chunks.length; F++) c += this.chunks[F].length;
		let F = new Uint8Array(c), I = 0;
		for (let c = 0; c < this.chunks.length; c++) F.set(this.chunks[c], I), I += this.chunks[c].length;
		return this.chunks = [], F;
	}
	fork() {
		return this.stack.push({
			chunks: this.chunks,
			buf: this.buf
		}), this.chunks = [], this.buf = [], this;
	}
	join() {
		let c = this.finish(), F = this.stack.pop();
		if (!F) throw Error("invalid state, fork stack empty");
		return this.chunks = F.chunks, this.buf = F.buf, this.uint32(c.byteLength), this.raw(c);
	}
	tag(c, F) {
		return this.uint32((c << 3 | F) >>> 0);
	}
	raw(c) {
		return this.buf.length && (this.chunks.push(new Uint8Array(this.buf)), this.buf = []), this.chunks.push(c), this;
	}
	uint32(c) {
		for (assertUInt32(c); c > 127;) this.buf.push(c & 127 | 128), c >>>= 7;
		return this.buf.push(c), this;
	}
	int32(c) {
		return assertInt32(c), varint32write(c, this.buf), this;
	}
	bool(c) {
		return this.buf.push(c ? 1 : 0), this;
	}
	bytes(c) {
		return this.uint32(c.byteLength), this.raw(c);
	}
	string(c) {
		let F = this.textEncoder.encode(c);
		return this.uint32(F.byteLength), this.raw(F);
	}
	float(c) {
		assertFloat32(c);
		let F = new Uint8Array(4);
		return new DataView(F.buffer).setFloat32(0, c, !0), this.raw(F);
	}
	double(c) {
		let F = new Uint8Array(8);
		return new DataView(F.buffer).setFloat64(0, c, !0), this.raw(F);
	}
	fixed32(c) {
		assertUInt32(c);
		let F = new Uint8Array(4);
		return new DataView(F.buffer).setUint32(0, c, !0), this.raw(F);
	}
	sfixed32(c) {
		assertInt32(c);
		let F = new Uint8Array(4);
		return new DataView(F.buffer).setInt32(0, c, !0), this.raw(F);
	}
	sint32(c) {
		return assertInt32(c), c = (c << 1 ^ c >> 31) >>> 0, varint32write(c, this.buf), this;
	}
	sfixed64(c) {
		let F = new Uint8Array(8), I = new DataView(F.buffer), L = protoInt64.enc(c);
		return I.setInt32(0, L.lo, !0), I.setInt32(4, L.hi, !0), this.raw(F);
	}
	fixed64(c) {
		let F = new Uint8Array(8), I = new DataView(F.buffer), L = protoInt64.uEnc(c);
		return I.setInt32(0, L.lo, !0), I.setInt32(4, L.hi, !0), this.raw(F);
	}
	int64(c) {
		let F = protoInt64.enc(c);
		return varint64write(F.lo, F.hi, this.buf), this;
	}
	sint64(c) {
		let F = protoInt64.enc(c), I = F.hi >> 31;
		return varint64write(F.lo << 1 ^ I, (F.hi << 1 | F.lo >>> 31) ^ I, this.buf), this;
	}
	uint64(c) {
		let F = protoInt64.uEnc(c);
		return varint64write(F.lo, F.hi, this.buf), this;
	}
}, BinaryReader = class {
	constructor(c, F) {
		this.varint64 = varint64read, this.uint32 = varint32read, this.buf = c, this.len = c.length, this.pos = 0, this.view = new DataView(c.buffer, c.byteOffset, c.byteLength), this.textDecoder = F ?? new TextDecoder();
	}
	tag() {
		let c = this.uint32(), F = c >>> 3, I = c & 7;
		if (F <= 0 || I < 0 || I > 5) throw Error("illegal tag: field no " + F + " wire type " + I);
		return [F, I];
	}
	skip(c, F) {
		let I = this.pos;
		switch (c) {
			case WireType.Varint:
				for (; this.buf[this.pos++] & 128;);
				break;
			case WireType.Bit64: this.pos += 4;
			case WireType.Bit32:
				this.pos += 4;
				break;
			case WireType.LengthDelimited:
				let I = this.uint32();
				this.pos += I;
				break;
			case WireType.StartGroup:
				for (;;) {
					let c = _slicedToArray(this.tag(), 2), I = c[0], L = c[1];
					if (L === WireType.EndGroup) {
						if (F !== void 0 && I !== F) throw Error("invalid end group tag");
						break;
					}
					this.skip(L, I);
				}
				break;
			default: throw Error("cant skip wire type " + c);
		}
		return this.assertBounds(), this.buf.subarray(I, this.pos);
	}
	assertBounds() {
		if (this.pos > this.len) throw RangeError("premature EOF");
	}
	int32() {
		return this.uint32() | 0;
	}
	sint32() {
		let c = this.uint32();
		return c >>> 1 ^ -(c & 1);
	}
	int64() {
		return protoInt64.dec(...this.varint64());
	}
	uint64() {
		return protoInt64.uDec(...this.varint64());
	}
	sint64() {
		let c = _slicedToArray(this.varint64(), 2), F = c[0], I = c[1], L = -(F & 1);
		return F = (F >>> 1 | (I & 1) << 31) ^ L, I = I >>> 1 ^ L, protoInt64.dec(F, I);
	}
	bool() {
		let c = _slicedToArray(this.varint64(), 2), F = c[0], I = c[1];
		return F !== 0 || I !== 0;
	}
	fixed32() {
		return this.view.getUint32((this.pos += 4) - 4, !0);
	}
	sfixed32() {
		return this.view.getInt32((this.pos += 4) - 4, !0);
	}
	fixed64() {
		return protoInt64.uDec(this.sfixed32(), this.sfixed32());
	}
	sfixed64() {
		return protoInt64.dec(this.sfixed32(), this.sfixed32());
	}
	float() {
		return this.view.getFloat32((this.pos += 4) - 4, !0);
	}
	double() {
		return this.view.getFloat64((this.pos += 8) - 8, !0);
	}
	bytes() {
		let c = this.uint32(), F = this.pos;
		return this.pos += c, this.assertBounds(), this.buf.subarray(F, F + c);
	}
	string() {
		return this.textDecoder.decode(this.bytes());
	}
};
function makeExtension(c, F, I, L) {
	let R;
	return {
		typeName: F,
		extendee: I,
		get field() {
			if (!R) {
				let I = typeof L == "function" ? L() : L;
				I.name = F.split(".").pop(), I.jsonName = `[${F}]`, R = c.util.newFieldList([I]).list()[0];
			}
			return R;
		},
		runtime: c
	};
}
function createExtensionContainer(c) {
	let F = c.field.localName, I = Object.create(null);
	return I[F] = initExtensionField(c), [I, () => I[F]];
}
function initExtensionField(c) {
	let F = c.field;
	if (F.repeated) return [];
	if (F.default !== void 0) return F.default;
	switch (F.kind) {
		case "enum": return F.T.values[0].no;
		case "scalar": return scalarZeroValue(F.T, F.L);
		case "message":
			let c = F.T, I = new c();
			return c.fieldWrapper ? c.fieldWrapper.unwrapField(I) : I;
		case "map": throw "map fields are not allowed to be extensions";
	}
}
function filterUnknownFields(c, F) {
	if (!F.repeated && (F.kind == "enum" || F.kind == "scalar")) {
		for (let I = c.length - 1; I >= 0; --I) if (c[I].no == F.no) return [c[I]];
		return [];
	}
	return c.filter((c) => c.no === F.no);
}
var encTable = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/".split(""), decTable = [];
for (let c = 0; c < encTable.length; c++) decTable[encTable[c].charCodeAt(0)] = c;
decTable[45] = encTable.indexOf("+"), decTable[95] = encTable.indexOf("/");
var protoBase64 = {
	dec(c) {
		let F = c.length * 3 / 4;
		c[c.length - 2] == "=" ? F -= 2 : c[c.length - 1] == "=" && --F;
		let I = new Uint8Array(F), L = 0, R = 0, z, B = 0;
		for (let F = 0; F < c.length; F++) {
			if (z = decTable[c.charCodeAt(F)], z === void 0) switch (c[F]) {
				case "=": R = 0;
				case "\n":
				case "\r":
				case "	":
				case " ": continue;
				default: throw Error("invalid base64 string.");
			}
			switch (R) {
				case 0:
					B = z, R = 1;
					break;
				case 1:
					I[L++] = B << 2 | (z & 48) >> 4, B = z, R = 2;
					break;
				case 2:
					I[L++] = (B & 15) << 4 | (z & 60) >> 2, B = z, R = 3;
					break;
				case 3:
					I[L++] = (B & 3) << 6 | z, R = 0;
					break;
			}
		}
		if (R == 1) throw Error("invalid base64 string.");
		return I.subarray(0, L);
	},
	enc(c) {
		let F = "", I = 0, L, R = 0;
		for (let z = 0; z < c.length; z++) switch (L = c[z], I) {
			case 0:
				F += encTable[L >> 2], R = (L & 3) << 4, I = 1;
				break;
			case 1:
				F += encTable[R | L >> 4], R = (L & 15) << 2, I = 2;
				break;
			case 2:
				F += encTable[R | L >> 6], F += encTable[L & 63], I = 0;
				break;
		}
		return I && (F += encTable[R], F += "=", I == 1 && (F += "=")), F;
	}
};
function getExtension(c, F, I) {
	assertExtendee(F, c);
	let L = F.runtime.bin.makeReadOptions(I), R = filterUnknownFields(c.getType().runtime.bin.listUnknownFields(c), F.field), z = _slicedToArray(createExtensionContainer(F), 2), B = z[0], V = z[1];
	for (let c of R) F.runtime.bin.readField(B, L.readerFactory(c.data), F.field, c.wireType, L);
	return V();
}
function setExtension(c, F, I, L) {
	assertExtendee(F, c);
	let R = F.runtime.bin.makeReadOptions(L), z = F.runtime.bin.makeWriteOptions(L);
	if (hasExtension(c, F)) {
		let I = c.getType().runtime.bin.listUnknownFields(c).filter((c) => c.no != F.field.no);
		c.getType().runtime.bin.discardUnknownFields(c);
		for (let F of I) c.getType().runtime.bin.onUnknownField(c, F.no, F.wireType, F.data);
	}
	let B = z.writerFactory(), V = F.field;
	!V.opt && !V.repeated && (V.kind == "enum" || V.kind == "scalar") && (V = Object.assign(Object.assign({}, F.field), { opt: !0 })), F.runtime.bin.writeField(V, I, B, z);
	let H = R.readerFactory(B.finish());
	for (; H.pos < H.len;) {
		let F = _slicedToArray(H.tag(), 2), I = F[0], L = F[1], R = H.skip(L, I);
		c.getType().runtime.bin.onUnknownField(c, I, L, R);
	}
}
function hasExtension(c, F) {
	let I = c.getType();
	return F.extendee.typeName === I.typeName && !!I.runtime.bin.listUnknownFields(c).find((c) => c.no == F.field.no);
}
function assertExtendee(c, F) {
	assert(c.extendee.typeName == F.getType().typeName, `extension ${c.typeName} can only be applied to message ${c.extendee.typeName}`);
}
function isFieldSet(c, F) {
	let I = c.localName;
	if (c.repeated) return F[I].length > 0;
	if (c.oneof) return F[c.oneof.localName].case === I;
	switch (c.kind) {
		case "enum":
		case "scalar": return c.opt || c.req ? F[I] !== void 0 : c.kind == "enum" ? F[I] !== c.T.values[0].no : !isScalarZeroValue(c.T, F[I]);
		case "message": return F[I] !== void 0;
		case "map": return Object.keys(F[I]).length > 0;
	}
}
function clearField(c, F) {
	let I = c.localName, L = !c.opt && !c.req;
	if (c.repeated) F[I] = [];
	else if (c.oneof) F[c.oneof.localName] = { case: void 0 };
	else switch (c.kind) {
		case "map":
			F[I] = {};
			break;
		case "enum":
			F[I] = L ? c.T.values[0].no : void 0;
			break;
		case "scalar":
			F[I] = L ? scalarZeroValue(c.T, c.L) : void 0;
			break;
		case "message":
			F[I] = void 0;
			break;
	}
}
function isMessage(c, F) {
	if (typeof c != "object" || !c || !Object.getOwnPropertyNames(Message.prototype).every((F) => F in c && typeof c[F] == "function")) return !1;
	let I = c.getType();
	return I === null || typeof I != "function" || !("typeName" in I) || typeof I.typeName != "string" ? !1 : F === void 0 ? !0 : I.typeName == F.typeName;
}
function wrapField(c, F) {
	return isMessage(F) || !c.fieldWrapper ? F : c.fieldWrapper.wrapField(F);
}
ScalarType.DOUBLE, ScalarType.FLOAT, ScalarType.INT64, ScalarType.UINT64, ScalarType.INT32, ScalarType.UINT32, ScalarType.BOOL, ScalarType.STRING, ScalarType.BYTES;
var jsonReadDefaults = { ignoreUnknownFields: !1 }, jsonWriteDefaults = {
	emitDefaultValues: !1,
	enumAsInteger: !1,
	useProtoFieldName: !1,
	prettySpaces: 0
};
function makeReadOptions$1(c) {
	return c ? Object.assign(Object.assign({}, jsonReadDefaults), c) : jsonReadDefaults;
}
function makeWriteOptions$1(c) {
	return c ? Object.assign(Object.assign({}, jsonWriteDefaults), c) : jsonWriteDefaults;
}
var tokenNull = Symbol(), tokenIgnoredUnknownEnum = Symbol();
function makeJsonFormat() {
	return {
		makeReadOptions: makeReadOptions$1,
		makeWriteOptions: makeWriteOptions$1,
		readMessage(c, F, I, L) {
			if (F == null || Array.isArray(F) || typeof F != "object") throw Error(`cannot decode message ${c.typeName} from JSON: ${debugJsonValue(F)}`);
			L ??= new c();
			let R = /* @__PURE__ */ new Map(), z = I.typeRegistry;
			for (let V of Object.entries(F)) {
				var B = _slicedToArray(V, 2);
				let F = B[0], H = B[1], U = c.fields.findJsonName(F);
				if (U) {
					if (U.oneof) {
						if (H === null && U.kind == "scalar") continue;
						let I = R.get(U.oneof);
						if (I !== void 0) throw Error(`cannot decode message ${c.typeName} from JSON: multiple keys for oneof "${U.oneof.name}" present: "${I}", "${F}"`);
						R.set(U.oneof, F);
					}
					readField$1(L, H, U, I, c);
				} else {
					let R = !1;
					if (z?.findExtension && F.startsWith("[") && F.endsWith("]")) {
						let B = z.findExtension(F.substring(1, F.length - 1));
						if (B && B.extendee.typeName == c.typeName) {
							R = !0;
							let c = _slicedToArray(createExtensionContainer(B), 2), F = c[0], z = c[1];
							readField$1(F, H, B.field, I, B), setExtension(L, B, z(), I);
						}
					}
					if (!R && !I.ignoreUnknownFields) throw Error(`cannot decode message ${c.typeName} from JSON: key "${F}" is unknown`);
				}
			}
			return L;
		},
		writeMessage(c, F) {
			let I = c.getType(), L = {}, R;
			try {
				for (R of I.fields.byNumber()) {
					if (!isFieldSet(R, c)) {
						if (R.req) throw "required field not set";
						if (!F.emitDefaultValues || !canEmitFieldDefaultValue(R)) continue;
					}
					let I = R.oneof ? c[R.oneof.localName].value : c[R.localName], z = writeField$1(R, I, F);
					z !== void 0 && (L[F.useProtoFieldName ? R.name : R.jsonName] = z);
				}
				let z = F.typeRegistry;
				if (z?.findExtensionFor) for (let R of I.runtime.bin.listUnknownFields(c)) {
					let B = z.findExtensionFor(I.typeName, R.no);
					if (B && hasExtension(c, B)) {
						let I = getExtension(c, B, F), R = writeField$1(B.field, I, F);
						R !== void 0 && (L[B.field.jsonName] = R);
					}
				}
			} catch (c) {
				let F = R ? `cannot encode field ${I.typeName}.${R.name} to JSON` : `cannot encode message ${I.typeName} to JSON`, L = c instanceof Error ? c.message : String(c);
				throw Error(F + (L.length > 0 ? `: ${L}` : ""));
			}
			return L;
		},
		readScalar(c, F, I) {
			return readScalar$1(c, F, I ?? LongType.BIGINT, !0);
		},
		writeScalar(c, F, I) {
			if (F !== void 0 && (I || isScalarZeroValue(c, F))) return writeScalar$1(c, F);
		},
		debug: debugJsonValue
	};
}
function debugJsonValue(c) {
	if (c === null) return "null";
	switch (typeof c) {
		case "object": return Array.isArray(c) ? "array" : "object";
		case "string": return c.length > 100 ? "string" : `"${c.split("\"").join("\\\"")}"`;
		default: return String(c);
	}
}
function readField$1(c, F, I, L, R) {
	let B = I.localName;
	if (I.repeated) {
		if (assert(I.kind != "map"), F === null) return;
		if (!Array.isArray(F)) throw Error(`cannot decode field ${R.typeName}.${I.name} from JSON: ${debugJsonValue(F)}`);
		let V = c[B];
		for (let c of F) {
			if (c === null) throw Error(`cannot decode field ${R.typeName}.${I.name} from JSON: ${debugJsonValue(c)}`);
			switch (I.kind) {
				case "message":
					V.push(I.T.fromJson(c, L));
					break;
				case "enum":
					let F = readEnum(I.T, c, L.ignoreUnknownFields, !0);
					F !== tokenIgnoredUnknownEnum && V.push(F);
					break;
				case "scalar":
					try {
						V.push(readScalar$1(I.T, c, I.L, !0));
					} catch (F) {
						let L = `cannot decode field ${R.typeName}.${I.name} from JSON: ${debugJsonValue(c)}`;
						throw F instanceof Error && F.message.length > 0 && (L += `: ${F.message}`), Error(L);
					}
					break;
			}
		}
	} else if (I.kind == "map") {
		if (F === null) return;
		if (typeof F != "object" || Array.isArray(F)) throw Error(`cannot decode field ${R.typeName}.${I.name} from JSON: ${debugJsonValue(F)}`);
		let z = c[B];
		for (let c of Object.entries(F)) {
			var V = _slicedToArray(c, 2);
			let B = V[0], H = V[1];
			if (H === null) throw Error(`cannot decode field ${R.typeName}.${I.name} from JSON: map value null`);
			let U;
			try {
				U = readMapKey(I.K, B);
			} catch (c) {
				let L = `cannot decode map key for field ${R.typeName}.${I.name} from JSON: ${debugJsonValue(F)}`;
				throw c instanceof Error && c.message.length > 0 && (L += `: ${c.message}`), Error(L);
			}
			switch (I.V.kind) {
				case "message":
					z[U] = I.V.T.fromJson(H, L);
					break;
				case "enum":
					let c = readEnum(I.V.T, H, L.ignoreUnknownFields, !0);
					c !== tokenIgnoredUnknownEnum && (z[U] = c);
					break;
				case "scalar":
					try {
						z[U] = readScalar$1(I.V.T, H, LongType.BIGINT, !0);
					} catch (c) {
						let L = `cannot decode map value for field ${R.typeName}.${I.name} from JSON: ${debugJsonValue(F)}`;
						throw c instanceof Error && c.message.length > 0 && (L += `: ${c.message}`), Error(L);
					}
					break;
			}
		}
	} else switch (I.oneof && (c = c[I.oneof.localName] = { case: B }, B = "value"), I.kind) {
		case "message":
			let z = I.T;
			if (F === null && z.typeName != "google.protobuf.Value") return;
			let V = c[B];
			isMessage(V) ? V.fromJson(F, L) : (c[B] = V = z.fromJson(F, L), z.fieldWrapper && !I.oneof && (c[B] = z.fieldWrapper.unwrapField(V)));
			break;
		case "enum":
			let H = readEnum(I.T, F, L.ignoreUnknownFields, !1);
			switch (H) {
				case tokenNull:
					clearField(I, c);
					break;
				case tokenIgnoredUnknownEnum: break;
				default:
					c[B] = H;
					break;
			}
			break;
		case "scalar":
			try {
				let L = readScalar$1(I.T, F, I.L, !1);
				switch (L) {
					case tokenNull:
						clearField(I, c);
						break;
					default:
						c[B] = L;
						break;
				}
			} catch (c) {
				let L = `cannot decode field ${R.typeName}.${I.name} from JSON: ${debugJsonValue(F)}`;
				throw c instanceof Error && c.message.length > 0 && (L += `: ${c.message}`), Error(L);
			}
			break;
	}
}
function readMapKey(c, F) {
	if (c === ScalarType.BOOL) switch (F) {
		case "true":
			F = !0;
			break;
		case "false":
			F = !1;
			break;
	}
	return readScalar$1(c, F, LongType.BIGINT, !0).toString();
}
function readScalar$1(c, F, I, L) {
	if (F === null) return L ? scalarZeroValue(c, I) : tokenNull;
	switch (c) {
		case ScalarType.DOUBLE:
		case ScalarType.FLOAT:
			if (F === "NaN") return NaN;
			if (F === "Infinity") return Infinity;
			if (F === "-Infinity") return -Infinity;
			if (F === "" || typeof F == "string" && F.trim().length !== F.length || typeof F != "string" && typeof F != "number") break;
			let L = Number(F);
			if (Number.isNaN(L) || !Number.isFinite(L)) break;
			return c == ScalarType.FLOAT && assertFloat32(L), L;
		case ScalarType.INT32:
		case ScalarType.FIXED32:
		case ScalarType.SFIXED32:
		case ScalarType.SINT32:
		case ScalarType.UINT32:
			let R;
			if (typeof F == "number" ? R = F : typeof F == "string" && F.length > 0 && F.trim().length === F.length && (R = Number(F)), R === void 0) break;
			return c == ScalarType.UINT32 || c == ScalarType.FIXED32 ? assertUInt32(R) : assertInt32(R), R;
		case ScalarType.INT64:
		case ScalarType.SFIXED64:
		case ScalarType.SINT64:
			if (typeof F != "number" && typeof F != "string") break;
			let z = protoInt64.parse(F);
			return I ? z.toString() : z;
		case ScalarType.FIXED64:
		case ScalarType.UINT64:
			if (typeof F != "number" && typeof F != "string") break;
			let B = protoInt64.uParse(F);
			return I ? B.toString() : B;
		case ScalarType.BOOL:
			if (typeof F != "boolean") break;
			return F;
		case ScalarType.STRING:
			if (typeof F != "string") break;
			return F;
		case ScalarType.BYTES:
			if (F === "") return new Uint8Array();
			if (typeof F != "string") break;
			return protoBase64.dec(F);
	}
	throw Error();
}
function readEnum(c, F, I, L) {
	if (F === null) return c.typeName == "google.protobuf.NullValue" ? 0 : L ? c.values[0].no : tokenNull;
	switch (typeof F) {
		case "number":
			if (Number.isInteger(F)) return F;
			break;
		case "string":
			let L = c.findName(F);
			if (L !== void 0) return L.no;
			if (I) return tokenIgnoredUnknownEnum;
			break;
	}
	throw Error(`cannot decode enum ${c.typeName} from JSON: ${debugJsonValue(F)}`);
}
function canEmitFieldDefaultValue(c) {
	return c.repeated || c.kind == "map" ? !0 : !(c.oneof || c.kind == "message" || c.opt || c.req);
}
function writeField$1(c, F, I) {
	if (c.kind == "map") {
		assert(typeof F == "object" && !!F);
		let V = {}, H = Object.entries(F);
		switch (c.V.kind) {
			case "scalar":
				for (let F of H) {
					var L = _slicedToArray(F, 2);
					let I = L[0], R = L[1];
					V[I.toString()] = writeScalar$1(c.V.T, R);
				}
				break;
			case "message":
				for (let c of H) {
					var R = _slicedToArray(c, 2);
					let F = R[0], L = R[1];
					V[F.toString()] = L.toJson(I);
				}
				break;
			case "enum":
				let F = c.V.T;
				for (let c of H) {
					var B = _slicedToArray(c, 2);
					let L = B[0], R = B[1];
					V[L.toString()] = writeEnum(F, R, I.enumAsInteger);
				}
				break;
		}
		return I.emitDefaultValues || H.length > 0 ? V : void 0;
	}
	if (c.repeated) {
		assert(Array.isArray(F));
		let L = [];
		switch (c.kind) {
			case "scalar":
				for (let I = 0; I < F.length; I++) L.push(writeScalar$1(c.T, F[I]));
				break;
			case "enum":
				for (let R = 0; R < F.length; R++) L.push(writeEnum(c.T, F[R], I.enumAsInteger));
				break;
			case "message":
				for (let c = 0; c < F.length; c++) L.push(F[c].toJson(I));
				break;
		}
		return I.emitDefaultValues || L.length > 0 ? L : void 0;
	}
	switch (c.kind) {
		case "scalar": return writeScalar$1(c.T, F);
		case "enum": return writeEnum(c.T, F, I.enumAsInteger);
		case "message": return wrapField(c.T, F).toJson(I);
	}
}
function writeEnum(c, F, I) {
	return assert(typeof F == "number"), c.typeName == "google.protobuf.NullValue" ? null : I ? F : c.findNumber(F)?.name ?? F;
}
function writeScalar$1(c, F) {
	switch (c) {
		case ScalarType.INT32:
		case ScalarType.SFIXED32:
		case ScalarType.SINT32:
		case ScalarType.FIXED32:
		case ScalarType.UINT32: return assert(typeof F == "number"), F;
		case ScalarType.FLOAT:
		case ScalarType.DOUBLE: return assert(typeof F == "number"), Number.isNaN(F) ? "NaN" : F === Infinity ? "Infinity" : F === -Infinity ? "-Infinity" : F;
		case ScalarType.STRING: return assert(typeof F == "string"), F;
		case ScalarType.BOOL: return assert(typeof F == "boolean"), F;
		case ScalarType.UINT64:
		case ScalarType.FIXED64:
		case ScalarType.INT64:
		case ScalarType.SFIXED64:
		case ScalarType.SINT64: return assert(typeof F == "bigint" || typeof F == "string" || typeof F == "number"), F.toString();
		case ScalarType.BYTES: return assert(F instanceof Uint8Array), protoBase64.enc(F);
	}
}
var unknownFieldsSymbol = Symbol("@bufbuild/protobuf/unknown-fields"), readDefaults = {
	readUnknownFields: !0,
	readerFactory: (c) => new BinaryReader(c)
}, writeDefaults = {
	writeUnknownFields: !0,
	writerFactory: () => new BinaryWriter()
};
function makeReadOptions(c) {
	return c ? Object.assign(Object.assign({}, readDefaults), c) : readDefaults;
}
function makeWriteOptions(c) {
	return c ? Object.assign(Object.assign({}, writeDefaults), c) : writeDefaults;
}
function makeBinaryFormat() {
	return {
		makeReadOptions,
		makeWriteOptions,
		listUnknownFields(c) {
			return c[unknownFieldsSymbol] ?? [];
		},
		discardUnknownFields(c) {
			delete c[unknownFieldsSymbol];
		},
		writeUnknownFields(c, F) {
			let I = c[unknownFieldsSymbol];
			if (I) for (let c of I) F.tag(c.no, c.wireType).raw(c.data);
		},
		onUnknownField(c, F, I, L) {
			let R = c;
			Array.isArray(R[unknownFieldsSymbol]) || (R[unknownFieldsSymbol] = []), R[unknownFieldsSymbol].push({
				no: F,
				wireType: I,
				data: L
			});
		},
		readMessage(c, F, I, L, R) {
			let z = c.getType(), B = R ? F.len : F.pos + I, V, H;
			for (; F.pos < B;) {
				var U = _slicedToArray(F.tag(), 2);
				if (V = U[0], H = U[1], R === !0 && H == WireType.EndGroup) break;
				let I = z.fields.find(V);
				if (!I) {
					let I = F.skip(H, V);
					L.readUnknownFields && this.onUnknownField(c, V, H, I);
					continue;
				}
				readField(c, F, I, H, L);
			}
			if (R && (H != WireType.EndGroup || V !== I)) throw Error("invalid end group tag");
		},
		readField,
		writeMessage(c, F, I) {
			let L = c.getType();
			for (let R of L.fields.byNumber()) {
				if (!isFieldSet(R, c)) {
					if (R.req) throw Error(`cannot encode field ${L.typeName}.${R.name} to binary: required field not set`);
					continue;
				}
				writeField(R, R.oneof ? c[R.oneof.localName].value : c[R.localName], F, I);
			}
			return I.writeUnknownFields && this.writeUnknownFields(c, F), F;
		},
		writeField(c, F, I, L) {
			F !== void 0 && writeField(c, F, I, L);
		}
	};
}
function readField(c, F, I, L, R) {
	let z = I.repeated, B = I.localName;
	switch (I.oneof && (c = c[I.oneof.localName], c.case != B && delete c.value, c.case = B, B = "value"), I.kind) {
		case "scalar":
		case "enum":
			let V = I.kind == "enum" ? ScalarType.INT32 : I.T, H = readScalar;
			if (I.kind == "scalar" && I.L > 0 && (H = readScalarLTString), z) {
				let I = c[B];
				if (L == WireType.LengthDelimited && V != ScalarType.STRING && V != ScalarType.BYTES) {
					let c = F.uint32() + F.pos;
					for (; F.pos < c;) I.push(H(F, V));
				} else I.push(H(F, V));
			} else c[B] = H(F, V);
			break;
		case "message":
			let U = I.T;
			z ? c[B].push(readMessageField(F, new U(), R, I)) : isMessage(c[B]) ? readMessageField(F, c[B], R, I) : (c[B] = readMessageField(F, new U(), R, I), U.fieldWrapper && !I.oneof && !I.repeated && (c[B] = U.fieldWrapper.unwrapField(c[B])));
			break;
		case "map":
			let W = _slicedToArray(readMapEntry(I, F, R), 2), G = W[0], K = W[1];
			c[B][G] = K;
			break;
	}
}
function readMessageField(c, F, I, L) {
	let R = F.getType().runtime.bin, z = L?.delimited;
	return R.readMessage(F, c, z ? L.no : c.uint32(), I, z), F;
}
function readMapEntry(c, F, I) {
	let L = F.uint32(), R = F.pos + L, z, B;
	for (; F.pos < R;) switch (_slicedToArray(F.tag(), 1)[0]) {
		case 1:
			z = readScalar(F, c.K);
			break;
		case 2:
			switch (c.V.kind) {
				case "scalar":
					B = readScalar(F, c.V.T);
					break;
				case "enum":
					B = F.int32();
					break;
				case "message":
					B = readMessageField(F, new c.V.T(), I, void 0);
					break;
			}
			break;
	}
	if (z === void 0 && (z = scalarZeroValue(c.K, LongType.BIGINT)), typeof z != "string" && typeof z != "number" && (z = z.toString()), B === void 0) switch (c.V.kind) {
		case "scalar":
			B = scalarZeroValue(c.V.T, LongType.BIGINT);
			break;
		case "enum":
			B = c.V.T.values[0].no;
			break;
		case "message":
			B = new c.V.T();
			break;
	}
	return [z, B];
}
function readScalarLTString(c, F) {
	let I = readScalar(c, F);
	return typeof I == "bigint" ? I.toString() : I;
}
function readScalar(c, F) {
	switch (F) {
		case ScalarType.STRING: return c.string();
		case ScalarType.BOOL: return c.bool();
		case ScalarType.DOUBLE: return c.double();
		case ScalarType.FLOAT: return c.float();
		case ScalarType.INT32: return c.int32();
		case ScalarType.INT64: return c.int64();
		case ScalarType.UINT64: return c.uint64();
		case ScalarType.FIXED64: return c.fixed64();
		case ScalarType.BYTES: return c.bytes();
		case ScalarType.FIXED32: return c.fixed32();
		case ScalarType.SFIXED32: return c.sfixed32();
		case ScalarType.SFIXED64: return c.sfixed64();
		case ScalarType.SINT64: return c.sint64();
		case ScalarType.UINT32: return c.uint32();
		case ScalarType.SINT32: return c.sint32();
	}
}
function writeField(c, F, I, L) {
	assert(F !== void 0);
	let R = c.repeated;
	switch (c.kind) {
		case "scalar":
		case "enum":
			let V = c.kind == "enum" ? ScalarType.INT32 : c.T;
			if (R) if (assert(Array.isArray(F)), c.packed) writePacked(I, V, c.no, F);
			else for (let L of F) writeScalar(I, V, c.no, L);
			else writeScalar(I, V, c.no, F);
			break;
		case "message":
			if (R) {
				assert(Array.isArray(F));
				for (let R of F) writeMessageField(I, L, c, R);
			} else writeMessageField(I, L, c, F);
			break;
		case "map":
			assert(typeof F == "object" && !!F);
			for (let R of Object.entries(F)) {
				var B = _slicedToArray(R, 2);
				let F = B[0], z = B[1];
				writeMapEntry(I, L, c, F, z);
			}
			break;
	}
}
function writeMapEntry(c, F, I, L, R) {
	c.tag(I.no, WireType.LengthDelimited), c.fork();
	let B = L;
	switch (I.K) {
		case ScalarType.INT32:
		case ScalarType.FIXED32:
		case ScalarType.UINT32:
		case ScalarType.SFIXED32:
		case ScalarType.SINT32:
			B = Number.parseInt(L);
			break;
		case ScalarType.BOOL:
			assert(L == "true" || L == "false"), B = L == "true";
			break;
	}
	switch (writeScalar(c, I.K, 1, B), I.V.kind) {
		case "scalar":
			writeScalar(c, I.V.T, 2, R);
			break;
		case "enum":
			writeScalar(c, ScalarType.INT32, 2, R);
			break;
		case "message":
			assert(R !== void 0), c.tag(2, WireType.LengthDelimited).bytes(R.toBinary(F));
			break;
	}
	c.join();
}
function writeMessageField(c, F, I, L) {
	let R = wrapField(I.T, L);
	I.delimited ? c.tag(I.no, WireType.StartGroup).raw(R.toBinary(F)).tag(I.no, WireType.EndGroup) : c.tag(I.no, WireType.LengthDelimited).bytes(R.toBinary(F));
}
function writeScalar(c, F, I, L) {
	assert(L !== void 0);
	let R = _slicedToArray(scalarTypeInfo(F), 2), B = R[0], V = R[1];
	c.tag(I, B)[V](L);
}
function writePacked(c, F, I, L) {
	if (!L.length) return;
	c.tag(I, WireType.LengthDelimited).fork();
	let R = _slicedToArray(scalarTypeInfo(F), 2)[1];
	for (let F = 0; F < L.length; F++) c[R](L[F]);
	c.join();
}
function scalarTypeInfo(c) {
	let F = WireType.Varint;
	switch (c) {
		case ScalarType.BYTES:
		case ScalarType.STRING:
			F = WireType.LengthDelimited;
			break;
		case ScalarType.DOUBLE:
		case ScalarType.FIXED64:
		case ScalarType.SFIXED64:
			F = WireType.Bit64;
			break;
		case ScalarType.FIXED32:
		case ScalarType.SFIXED32:
		case ScalarType.FLOAT:
			F = WireType.Bit32;
			break;
	}
	let I = ScalarType[c].toLowerCase();
	return [F, I];
}
function makeUtilCommon() {
	return {
		setEnumType,
		initPartial(c, F) {
			if (c === void 0) return;
			let I = F.getType();
			for (let R of I.fields.byMember()) {
				let I = R.localName, z = F, B = c;
				if (B[I] != null) switch (R.kind) {
					case "oneof":
						let c = B[I].case;
						if (c === void 0) continue;
						let F = R.findField(c), V = B[I].value;
						F && F.kind == "message" && !isMessage(V, F.T) ? V = new F.T(V) : F && F.kind === "scalar" && F.T === ScalarType.BYTES && (V = toU8Arr(V)), z[I] = {
							case: c,
							value: V
						};
						break;
					case "scalar":
					case "enum":
						let H = B[I];
						R.T === ScalarType.BYTES && (H = R.repeated ? H.map(toU8Arr) : toU8Arr(H)), z[I] = H;
						break;
					case "map":
						switch (R.V.kind) {
							case "scalar":
							case "enum":
								if (R.V.T === ScalarType.BYTES) for (let c of Object.entries(B[I])) {
									var L = _slicedToArray(c, 2);
									let F = L[0], R = L[1];
									z[I][F] = toU8Arr(R);
								}
								else Object.assign(z[I], B[I]);
								break;
							case "message":
								let c = R.V.T;
								for (let F of Object.keys(B[I])) {
									let L = B[I][F];
									c.fieldWrapper || (L = new c(L)), z[I][F] = L;
								}
								break;
						}
						break;
					case "message":
						let U = R.T;
						if (R.repeated) z[I] = B[I].map((c) => isMessage(c, U) ? c : new U(c));
						else {
							let c = B[I];
							U.fieldWrapper ? U.typeName === "google.protobuf.BytesValue" ? z[I] = toU8Arr(c) : z[I] = c : z[I] = isMessage(c, U) ? c : new U(c);
						}
						break;
				}
			}
		},
		equals(c, F, I) {
			return F === I ? !0 : !F || !I ? !1 : c.fields.byMember().every((c) => {
				let L = F[c.localName], R = I[c.localName];
				if (c.repeated) {
					if (L.length !== R.length) return !1;
					switch (c.kind) {
						case "message": return L.every((F, I) => c.T.equals(F, R[I]));
						case "scalar": return L.every((F, I) => scalarEquals(c.T, F, R[I]));
						case "enum": return L.every((c, F) => scalarEquals(ScalarType.INT32, c, R[F]));
					}
					throw Error(`repeated cannot contain ${c.kind}`);
				}
				switch (c.kind) {
					case "message":
						let F = L, I = R;
						return c.T.fieldWrapper && (F !== void 0 && !isMessage(F) && (F = c.T.fieldWrapper.wrapField(F)), I !== void 0 && !isMessage(I) && (I = c.T.fieldWrapper.wrapField(I))), c.T.equals(F, I);
					case "enum": return scalarEquals(ScalarType.INT32, L, R);
					case "scalar": return scalarEquals(c.T, L, R);
					case "oneof":
						if (L.case !== R.case) return !1;
						let z = c.findField(L.case);
						if (z === void 0) return !0;
						switch (z.kind) {
							case "message": return z.T.equals(L.value, R.value);
							case "enum": return scalarEquals(ScalarType.INT32, L.value, R.value);
							case "scalar": return scalarEquals(z.T, L.value, R.value);
						}
						throw Error(`oneof cannot contain ${z.kind}`);
					case "map":
						let B = Object.keys(L).concat(Object.keys(R));
						switch (c.V.kind) {
							case "message":
								let F = c.V.T;
								return B.every((c) => F.equals(L[c], R[c]));
							case "enum": return B.every((c) => scalarEquals(ScalarType.INT32, L[c], R[c]));
							case "scalar":
								let I = c.V.T;
								return B.every((c) => scalarEquals(I, L[c], R[c]));
						}
						break;
				}
			});
		},
		clone(c) {
			let F = c.getType(), I = new F(), L = I;
			for (let I of F.fields.byMember()) {
				let F = c[I.localName], z;
				if (I.repeated) z = F.map(cloneSingularField);
				else if (I.kind == "map") {
					z = L[I.localName];
					for (let c of Object.entries(F)) {
						var R = _slicedToArray(c, 2);
						let F = R[0], I = R[1];
						z[F] = cloneSingularField(I);
					}
				} else z = I.kind == "oneof" ? I.findField(F.case) ? {
					case: F.case,
					value: cloneSingularField(F.value)
				} : { case: void 0 } : cloneSingularField(F);
				L[I.localName] = z;
			}
			for (let I of F.runtime.bin.listUnknownFields(c)) F.runtime.bin.onUnknownField(L, I.no, I.wireType, I.data);
			return I;
		}
	};
}
function cloneSingularField(c) {
	if (c === void 0) return c;
	if (isMessage(c)) return c.clone();
	if (c instanceof Uint8Array) {
		let F = new Uint8Array(c.byteLength);
		return F.set(c), F;
	}
	return c;
}
function toU8Arr(c) {
	return c instanceof Uint8Array ? c : new Uint8Array(c);
}
function makeProtoRuntime(c, F, I) {
	return {
		syntax: c,
		json: makeJsonFormat(),
		bin: makeBinaryFormat(),
		util: Object.assign(Object.assign({}, makeUtilCommon()), {
			newFieldList: F,
			initFields: I
		}),
		makeMessageType(c, F, I) {
			return makeMessageType(this, c, F, I);
		},
		makeEnum,
		makeEnumType,
		getEnumType,
		makeExtension(c, F, I) {
			return makeExtension(this, c, F, I);
		}
	};
}
var InternalFieldList = class {
	constructor(c, F) {
		this._fields = c, this._normalizer = F;
	}
	findJsonName(c) {
		if (!this.jsonNames) {
			let c = {};
			for (let F of this.list()) c[F.jsonName] = c[F.name] = F;
			this.jsonNames = c;
		}
		return this.jsonNames[c];
	}
	find(c) {
		if (!this.numbers) {
			let c = {};
			for (let F of this.list()) c[F.no] = F;
			this.numbers = c;
		}
		return this.numbers[c];
	}
	list() {
		return this.all ||= this._normalizer(this._fields), this.all;
	}
	byNumber() {
		return this.numbersAsc ||= this.list().concat().sort((c, F) => c.no - F.no), this.numbersAsc;
	}
	byMember() {
		if (!this.members) {
			this.members = [];
			let c = this.members, F;
			for (let I of this.list()) I.oneof ? I.oneof !== F && (F = I.oneof, c.push(F)) : c.push(I);
		}
		return this.members;
	}
};
function localFieldName(c, F) {
	let I = protoCamelCase(c);
	return F ? I : safeObjectProperty(safeMessageProperty(I));
}
function localOneofName(c) {
	return localFieldName(c, !1);
}
var fieldJsonName = protoCamelCase;
function protoCamelCase(c) {
	let F = !1, I = [];
	for (let L = 0; L < c.length; L++) {
		let R = c.charAt(L);
		switch (R) {
			case "_":
				F = !0;
				break;
			case "0":
			case "1":
			case "2":
			case "3":
			case "4":
			case "5":
			case "6":
			case "7":
			case "8":
			case "9":
				I.push(R), F = !1;
				break;
			default:
				F && (F = !1, R = R.toUpperCase()), I.push(R);
				break;
		}
	}
	return I.join("");
}
var reservedObjectProperties = new Set([
	"constructor",
	"toString",
	"toJSON",
	"valueOf"
]), reservedMessageProperties = new Set([
	"getType",
	"clone",
	"equals",
	"fromBinary",
	"fromJson",
	"fromJsonString",
	"toBinary",
	"toJson",
	"toJsonString",
	"toObject"
]), fallback = (c) => `${c}\$`, safeMessageProperty = (c) => reservedMessageProperties.has(c) ? fallback(c) : c, safeObjectProperty = (c) => reservedObjectProperties.has(c) ? fallback(c) : c, InternalOneofInfo = class {
	constructor(c) {
		this.kind = "oneof", this.repeated = !1, this.packed = !1, this.opt = !1, this.req = !1, this.default = void 0, this.fields = [], this.name = c, this.localName = localOneofName(c);
	}
	addField(c) {
		assert(c.oneof === this, `field ${c.name} not one of ${this.name}`), this.fields.push(c);
	}
	findField(c) {
		if (!this._lookup) {
			this._lookup = Object.create(null);
			for (let c = 0; c < this.fields.length; c++) this._lookup[this.fields[c].localName] = this.fields[c];
		}
		return this._lookup[c];
	}
};
function normalizeFieldInfos(c, F) {
	let I = [], L;
	for (let F of typeof c == "function" ? c() : c) {
		let c = F;
		if (c.localName = localFieldName(F.name, F.oneof !== void 0), c.jsonName = F.jsonName ?? fieldJsonName(F.name), c.repeated = F.repeated ?? !1, F.kind == "scalar" && (c.L = F.L ?? LongType.BIGINT), c.delimited = F.delimited ?? !1, c.req = F.req ?? !1, c.opt = F.opt ?? !1, F.packed === void 0 && (c.packed = F.kind == "enum" || F.kind == "scalar" && F.T != ScalarType.BYTES && F.T != ScalarType.STRING), F.oneof !== void 0) {
			let I = typeof F.oneof == "string" ? F.oneof : F.oneof.name;
			(!L || L.name != I) && (L = new InternalOneofInfo(I)), c.oneof = L, L.addField(c);
		}
		I.push(c);
	}
	return I;
}
var proto3 = makeProtoRuntime("proto3", (c) => new InternalFieldList(c, (c) => normalizeFieldInfos(c)), (c) => {
	for (let F of c.getType().fields.byMember()) {
		if (F.opt) continue;
		let I = F.localName, L = c;
		if (F.repeated) {
			L[I] = [];
			continue;
		}
		switch (F.kind) {
			case "oneof":
				L[I] = { case: void 0 };
				break;
			case "enum":
				L[I] = 0;
				break;
			case "map":
				L[I] = {};
				break;
			case "scalar":
				L[I] = scalarZeroValue(F.T, F.L);
				break;
		}
	}
}), Timestamp = class c extends Message {
	constructor(c) {
		super(), this.seconds = protoInt64.zero, this.nanos = 0, proto3.util.initPartial(c, this);
	}
	fromJson(c, F) {
		if (typeof c != "string") throw Error(`cannot decode google.protobuf.Timestamp from JSON: ${proto3.json.debug(c)}`);
		let I = c.match(/^([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})(?:Z|\.([0-9]{3,9})Z|([+-][0-9][0-9]:[0-9][0-9]))$/);
		if (!I) throw Error("cannot decode google.protobuf.Timestamp from JSON: invalid RFC 3339 string");
		let L = Date.parse(I[1] + "-" + I[2] + "-" + I[3] + "T" + I[4] + ":" + I[5] + ":" + I[6] + (I[8] ? I[8] : "Z"));
		if (Number.isNaN(L)) throw Error("cannot decode google.protobuf.Timestamp from JSON: invalid RFC 3339 string");
		if (L < Date.parse("0001-01-01T00:00:00Z") || L > Date.parse("9999-12-31T23:59:59Z")) throw Error("cannot decode message google.protobuf.Timestamp from JSON: must be from 0001-01-01T00:00:00Z to 9999-12-31T23:59:59Z inclusive");
		return this.seconds = protoInt64.parse(L / 1e3), this.nanos = 0, I[7] && (this.nanos = parseInt("1" + I[7] + "0".repeat(9 - I[7].length)) - 1e9), this;
	}
	toJson(c) {
		let F = Number(this.seconds) * 1e3;
		if (F < Date.parse("0001-01-01T00:00:00Z") || F > Date.parse("9999-12-31T23:59:59Z")) throw Error("cannot encode google.protobuf.Timestamp to JSON: must be from 0001-01-01T00:00:00Z to 9999-12-31T23:59:59Z inclusive");
		if (this.nanos < 0) throw Error("cannot encode google.protobuf.Timestamp to JSON: nanos must not be negative");
		let I = "Z";
		if (this.nanos > 0) {
			let c = (this.nanos + 1e9).toString().substring(1);
			I = c.substring(3) === "000000" ? "." + c.substring(0, 3) + "Z" : c.substring(6) === "000" ? "." + c.substring(0, 6) + "Z" : "." + c + "Z";
		}
		return new Date(F).toISOString().replace(".000Z", I);
	}
	toDate() {
		return new Date(Number(this.seconds) * 1e3 + Math.ceil(this.nanos / 1e6));
	}
	static now() {
		return c.fromDate(/* @__PURE__ */ new Date());
	}
	static fromDate(F) {
		let I = F.getTime();
		return new c({
			seconds: protoInt64.parse(Math.floor(I / 1e3)),
			nanos: I % 1e3 * 1e6
		});
	}
	static fromBinary(F, I) {
		return new c().fromBinary(F, I);
	}
	static fromJson(F, I) {
		return new c().fromJson(F, I);
	}
	static fromJsonString(F, I) {
		return new c().fromJsonString(F, I);
	}
	static equals(F, I) {
		return proto3.util.equals(c, F, I);
	}
};
Timestamp.runtime = proto3, Timestamp.typeName = "google.protobuf.Timestamp", Timestamp.fields = proto3.util.newFieldList(() => [{
	no: 1,
	name: "seconds",
	kind: "scalar",
	T: 3
}, {
	no: 2,
	name: "nanos",
	kind: "scalar",
	T: 5
}]);
var MetricsBatch = /* @__PURE__ */ proto3.makeMessageType("livekit.MetricsBatch", () => [
	{
		no: 1,
		name: "timestamp_ms",
		kind: "scalar",
		T: 3
	},
	{
		no: 2,
		name: "normalized_timestamp",
		kind: "message",
		T: Timestamp
	},
	{
		no: 3,
		name: "str_data",
		kind: "scalar",
		T: 9,
		repeated: !0
	},
	{
		no: 4,
		name: "time_series",
		kind: "message",
		T: TimeSeriesMetric,
		repeated: !0
	},
	{
		no: 5,
		name: "events",
		kind: "message",
		T: EventMetric,
		repeated: !0
	}
]), TimeSeriesMetric = /* @__PURE__ */ proto3.makeMessageType("livekit.TimeSeriesMetric", () => [
	{
		no: 1,
		name: "label",
		kind: "scalar",
		T: 13
	},
	{
		no: 2,
		name: "participant_identity",
		kind: "scalar",
		T: 13
	},
	{
		no: 3,
		name: "track_sid",
		kind: "scalar",
		T: 13
	},
	{
		no: 4,
		name: "samples",
		kind: "message",
		T: MetricSample,
		repeated: !0
	},
	{
		no: 5,
		name: "rid",
		kind: "scalar",
		T: 13
	}
]), MetricSample = /* @__PURE__ */ proto3.makeMessageType("livekit.MetricSample", () => [
	{
		no: 1,
		name: "timestamp_ms",
		kind: "scalar",
		T: 3
	},
	{
		no: 2,
		name: "normalized_timestamp",
		kind: "message",
		T: Timestamp
	},
	{
		no: 3,
		name: "value",
		kind: "scalar",
		T: 2
	}
]), EventMetric = /* @__PURE__ */ proto3.makeMessageType("livekit.EventMetric", () => [
	{
		no: 1,
		name: "label",
		kind: "scalar",
		T: 13
	},
	{
		no: 2,
		name: "participant_identity",
		kind: "scalar",
		T: 13
	},
	{
		no: 3,
		name: "track_sid",
		kind: "scalar",
		T: 13
	},
	{
		no: 4,
		name: "start_timestamp_ms",
		kind: "scalar",
		T: 3
	},
	{
		no: 5,
		name: "end_timestamp_ms",
		kind: "scalar",
		T: 3,
		opt: !0
	},
	{
		no: 6,
		name: "normalized_start_timestamp",
		kind: "message",
		T: Timestamp
	},
	{
		no: 7,
		name: "normalized_end_timestamp",
		kind: "message",
		T: Timestamp,
		opt: !0
	},
	{
		no: 8,
		name: "metadata",
		kind: "scalar",
		T: 9
	},
	{
		no: 9,
		name: "rid",
		kind: "scalar",
		T: 13
	}
]), BackupCodecPolicy$1 = /* @__PURE__ */ proto3.makeEnum("livekit.BackupCodecPolicy", [
	{
		no: 0,
		name: "PREFER_REGRESSION"
	},
	{
		no: 1,
		name: "SIMULCAST"
	},
	{
		no: 2,
		name: "REGRESSION"
	}
]), TrackType = /* @__PURE__ */ proto3.makeEnum("livekit.TrackType", [
	{
		no: 0,
		name: "AUDIO"
	},
	{
		no: 1,
		name: "VIDEO"
	},
	{
		no: 2,
		name: "DATA"
	}
]), TrackSource = /* @__PURE__ */ proto3.makeEnum("livekit.TrackSource", [
	{
		no: 0,
		name: "UNKNOWN"
	},
	{
		no: 1,
		name: "CAMERA"
	},
	{
		no: 2,
		name: "MICROPHONE"
	},
	{
		no: 3,
		name: "SCREEN_SHARE"
	},
	{
		no: 4,
		name: "SCREEN_SHARE_AUDIO"
	}
]), VideoQuality$1 = /* @__PURE__ */ proto3.makeEnum("livekit.VideoQuality", [
	{
		no: 0,
		name: "LOW"
	},
	{
		no: 1,
		name: "MEDIUM"
	},
	{
		no: 2,
		name: "HIGH"
	},
	{
		no: 3,
		name: "OFF"
	}
]), ConnectionQuality$1 = /* @__PURE__ */ proto3.makeEnum("livekit.ConnectionQuality", [
	{
		no: 0,
		name: "POOR"
	},
	{
		no: 1,
		name: "GOOD"
	},
	{
		no: 2,
		name: "EXCELLENT"
	},
	{
		no: 3,
		name: "LOST"
	}
]), ClientConfigSetting = /* @__PURE__ */ proto3.makeEnum("livekit.ClientConfigSetting", [
	{
		no: 0,
		name: "UNSET"
	},
	{
		no: 1,
		name: "DISABLED"
	},
	{
		no: 2,
		name: "ENABLED"
	}
]), DisconnectReason = /* @__PURE__ */ proto3.makeEnum("livekit.DisconnectReason", [
	{
		no: 0,
		name: "UNKNOWN_REASON"
	},
	{
		no: 1,
		name: "CLIENT_INITIATED"
	},
	{
		no: 2,
		name: "DUPLICATE_IDENTITY"
	},
	{
		no: 3,
		name: "SERVER_SHUTDOWN"
	},
	{
		no: 4,
		name: "PARTICIPANT_REMOVED"
	},
	{
		no: 5,
		name: "ROOM_DELETED"
	},
	{
		no: 6,
		name: "STATE_MISMATCH"
	},
	{
		no: 7,
		name: "JOIN_FAILURE"
	},
	{
		no: 8,
		name: "MIGRATION"
	},
	{
		no: 9,
		name: "SIGNAL_CLOSE"
	},
	{
		no: 10,
		name: "ROOM_CLOSED"
	},
	{
		no: 11,
		name: "USER_UNAVAILABLE"
	},
	{
		no: 12,
		name: "USER_REJECTED"
	},
	{
		no: 13,
		name: "SIP_TRUNK_FAILURE"
	},
	{
		no: 14,
		name: "CONNECTION_TIMEOUT"
	},
	{
		no: 15,
		name: "MEDIA_FAILURE"
	},
	{
		no: 16,
		name: "AGENT_ERROR"
	}
]), ReconnectReason = /* @__PURE__ */ proto3.makeEnum("livekit.ReconnectReason", [
	{
		no: 0,
		name: "RR_UNKNOWN"
	},
	{
		no: 1,
		name: "RR_SIGNAL_DISCONNECTED"
	},
	{
		no: 2,
		name: "RR_PUBLISHER_FAILED"
	},
	{
		no: 3,
		name: "RR_SUBSCRIBER_FAILED"
	},
	{
		no: 4,
		name: "RR_SWITCH_CANDIDATE"
	}
]), SubscriptionError = /* @__PURE__ */ proto3.makeEnum("livekit.SubscriptionError", [
	{
		no: 0,
		name: "SE_UNKNOWN"
	},
	{
		no: 1,
		name: "SE_CODEC_UNSUPPORTED"
	},
	{
		no: 2,
		name: "SE_TRACK_NOTFOUND"
	}
]), AudioTrackFeature = /* @__PURE__ */ proto3.makeEnum("livekit.AudioTrackFeature", [
	{
		no: 0,
		name: "TF_STEREO"
	},
	{
		no: 1,
		name: "TF_NO_DTX"
	},
	{
		no: 2,
		name: "TF_AUTO_GAIN_CONTROL"
	},
	{
		no: 3,
		name: "TF_ECHO_CANCELLATION"
	},
	{
		no: 4,
		name: "TF_NOISE_SUPPRESSION"
	},
	{
		no: 5,
		name: "TF_ENHANCED_NOISE_CANCELLATION"
	},
	{
		no: 6,
		name: "TF_PRECONNECT_BUFFER"
	}
]), PacketTrailerFeature = /* @__PURE__ */ proto3.makeEnum("livekit.PacketTrailerFeature", [
	{
		no: 0,
		name: "PTF_USER_TIMESTAMP"
	},
	{
		no: 1,
		name: "PTF_FRAME_ID"
	},
	{
		no: 2,
		name: "PTF_USER_DATA"
	}
]), Room$1 = /* @__PURE__ */ proto3.makeMessageType("livekit.Room", () => [
	{
		no: 1,
		name: "sid",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "name",
		kind: "scalar",
		T: 9
	},
	{
		no: 3,
		name: "empty_timeout",
		kind: "scalar",
		T: 13
	},
	{
		no: 14,
		name: "departure_timeout",
		kind: "scalar",
		T: 13
	},
	{
		no: 4,
		name: "max_participants",
		kind: "scalar",
		T: 13
	},
	{
		no: 5,
		name: "creation_time",
		kind: "scalar",
		T: 3
	},
	{
		no: 15,
		name: "creation_time_ms",
		kind: "scalar",
		T: 3
	},
	{
		no: 6,
		name: "turn_password",
		kind: "scalar",
		T: 9
	},
	{
		no: 7,
		name: "enabled_codecs",
		kind: "message",
		T: Codec,
		repeated: !0
	},
	{
		no: 8,
		name: "metadata",
		kind: "scalar",
		T: 9
	},
	{
		no: 9,
		name: "num_participants",
		kind: "scalar",
		T: 13
	},
	{
		no: 11,
		name: "num_publishers",
		kind: "scalar",
		T: 13
	},
	{
		no: 10,
		name: "active_recording",
		kind: "scalar",
		T: 8
	},
	{
		no: 13,
		name: "version",
		kind: "message",
		T: TimedVersion
	}
]), Codec = /* @__PURE__ */ proto3.makeMessageType("livekit.Codec", () => [{
	no: 1,
	name: "mime",
	kind: "scalar",
	T: 9
}, {
	no: 2,
	name: "fmtp_line",
	kind: "scalar",
	T: 9
}]), ParticipantPermission = /* @__PURE__ */ proto3.makeMessageType("livekit.ParticipantPermission", () => [
	{
		no: 1,
		name: "can_subscribe",
		kind: "scalar",
		T: 8
	},
	{
		no: 2,
		name: "can_publish",
		kind: "scalar",
		T: 8
	},
	{
		no: 3,
		name: "can_publish_data",
		kind: "scalar",
		T: 8
	},
	{
		no: 9,
		name: "can_publish_sources",
		kind: "enum",
		T: proto3.getEnumType(TrackSource),
		repeated: !0
	},
	{
		no: 7,
		name: "hidden",
		kind: "scalar",
		T: 8
	},
	{
		no: 8,
		name: "recorder",
		kind: "scalar",
		T: 8
	},
	{
		no: 10,
		name: "can_update_metadata",
		kind: "scalar",
		T: 8
	},
	{
		no: 11,
		name: "agent",
		kind: "scalar",
		T: 8
	},
	{
		no: 12,
		name: "can_subscribe_metrics",
		kind: "scalar",
		T: 8
	},
	{
		no: 13,
		name: "can_manage_agent_session",
		kind: "scalar",
		T: 8
	}
]), ParticipantInfo = /* @__PURE__ */ proto3.makeMessageType("livekit.ParticipantInfo", () => [
	{
		no: 1,
		name: "sid",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "identity",
		kind: "scalar",
		T: 9
	},
	{
		no: 3,
		name: "state",
		kind: "enum",
		T: proto3.getEnumType(ParticipantInfo_State)
	},
	{
		no: 4,
		name: "tracks",
		kind: "message",
		T: TrackInfo,
		repeated: !0
	},
	{
		no: 5,
		name: "metadata",
		kind: "scalar",
		T: 9
	},
	{
		no: 6,
		name: "joined_at",
		kind: "scalar",
		T: 3
	},
	{
		no: 17,
		name: "joined_at_ms",
		kind: "scalar",
		T: 3
	},
	{
		no: 9,
		name: "name",
		kind: "scalar",
		T: 9
	},
	{
		no: 10,
		name: "version",
		kind: "scalar",
		T: 13
	},
	{
		no: 11,
		name: "permission",
		kind: "message",
		T: ParticipantPermission
	},
	{
		no: 12,
		name: "region",
		kind: "scalar",
		T: 9
	},
	{
		no: 13,
		name: "is_publisher",
		kind: "scalar",
		T: 8
	},
	{
		no: 14,
		name: "kind",
		kind: "enum",
		T: proto3.getEnumType(ParticipantInfo_Kind)
	},
	{
		no: 15,
		name: "attributes",
		kind: "map",
		K: 9,
		V: {
			kind: "scalar",
			T: 9
		}
	},
	{
		no: 16,
		name: "disconnect_reason",
		kind: "enum",
		T: proto3.getEnumType(DisconnectReason)
	},
	{
		no: 18,
		name: "kind_details",
		kind: "enum",
		T: proto3.getEnumType(ParticipantInfo_KindDetail),
		repeated: !0
	},
	{
		no: 19,
		name: "data_tracks",
		kind: "message",
		T: DataTrackInfo$1,
		repeated: !0
	},
	{
		no: 20,
		name: "client_protocol",
		kind: "scalar",
		T: 5
	},
	{
		no: 21,
		name: "capabilities",
		kind: "enum",
		T: proto3.getEnumType(ClientInfo_Capability),
		repeated: !0
	}
]), ParticipantInfo_State = /* @__PURE__ */ proto3.makeEnum("livekit.ParticipantInfo.State", [
	{
		no: 0,
		name: "JOINING"
	},
	{
		no: 1,
		name: "JOINED"
	},
	{
		no: 2,
		name: "ACTIVE"
	},
	{
		no: 3,
		name: "DISCONNECTED"
	}
]), ParticipantInfo_Kind = /* @__PURE__ */ proto3.makeEnum("livekit.ParticipantInfo.Kind", [
	{
		no: 0,
		name: "STANDARD"
	},
	{
		no: 1,
		name: "INGRESS"
	},
	{
		no: 2,
		name: "EGRESS"
	},
	{
		no: 3,
		name: "SIP"
	},
	{
		no: 4,
		name: "AGENT"
	},
	{
		no: 7,
		name: "CONNECTOR"
	},
	{
		no: 8,
		name: "BRIDGE"
	}
]), ParticipantInfo_KindDetail = /* @__PURE__ */ proto3.makeEnum("livekit.ParticipantInfo.KindDetail", [
	{
		no: 0,
		name: "CLOUD_AGENT"
	},
	{
		no: 1,
		name: "FORWARDED"
	},
	{
		no: 2,
		name: "CONNECTOR_WHATSAPP"
	},
	{
		no: 3,
		name: "CONNECTOR_TWILIO"
	},
	{
		no: 4,
		name: "BRIDGE_RTSP"
	},
	{
		no: 5,
		name: "SIMULATION"
	}
]), Encryption_Type = /* @__PURE__ */ proto3.makeEnum("livekit.Encryption.Type", [
	{
		no: 0,
		name: "NONE"
	},
	{
		no: 1,
		name: "GCM"
	},
	{
		no: 2,
		name: "CUSTOM"
	}
]), SimulcastCodecInfo = /* @__PURE__ */ proto3.makeMessageType("livekit.SimulcastCodecInfo", () => [
	{
		no: 1,
		name: "mime_type",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "mid",
		kind: "scalar",
		T: 9
	},
	{
		no: 3,
		name: "cid",
		kind: "scalar",
		T: 9
	},
	{
		no: 4,
		name: "layers",
		kind: "message",
		T: VideoLayer,
		repeated: !0
	},
	{
		no: 5,
		name: "video_layer_mode",
		kind: "enum",
		T: proto3.getEnumType(VideoLayer_Mode)
	},
	{
		no: 6,
		name: "sdp_cid",
		kind: "scalar",
		T: 9
	}
]), TrackInfo = /* @__PURE__ */ proto3.makeMessageType("livekit.TrackInfo", () => [
	{
		no: 1,
		name: "sid",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "type",
		kind: "enum",
		T: proto3.getEnumType(TrackType)
	},
	{
		no: 3,
		name: "name",
		kind: "scalar",
		T: 9
	},
	{
		no: 4,
		name: "muted",
		kind: "scalar",
		T: 8
	},
	{
		no: 5,
		name: "width",
		kind: "scalar",
		T: 13
	},
	{
		no: 6,
		name: "height",
		kind: "scalar",
		T: 13
	},
	{
		no: 7,
		name: "simulcast",
		kind: "scalar",
		T: 8
	},
	{
		no: 8,
		name: "disable_dtx",
		kind: "scalar",
		T: 8
	},
	{
		no: 9,
		name: "source",
		kind: "enum",
		T: proto3.getEnumType(TrackSource)
	},
	{
		no: 10,
		name: "layers",
		kind: "message",
		T: VideoLayer,
		repeated: !0
	},
	{
		no: 11,
		name: "mime_type",
		kind: "scalar",
		T: 9
	},
	{
		no: 12,
		name: "mid",
		kind: "scalar",
		T: 9
	},
	{
		no: 13,
		name: "codecs",
		kind: "message",
		T: SimulcastCodecInfo,
		repeated: !0
	},
	{
		no: 14,
		name: "stereo",
		kind: "scalar",
		T: 8
	},
	{
		no: 15,
		name: "disable_red",
		kind: "scalar",
		T: 8
	},
	{
		no: 16,
		name: "encryption",
		kind: "enum",
		T: proto3.getEnumType(Encryption_Type)
	},
	{
		no: 17,
		name: "stream",
		kind: "scalar",
		T: 9
	},
	{
		no: 18,
		name: "version",
		kind: "message",
		T: TimedVersion
	},
	{
		no: 19,
		name: "audio_features",
		kind: "enum",
		T: proto3.getEnumType(AudioTrackFeature),
		repeated: !0
	},
	{
		no: 20,
		name: "backup_codec_policy",
		kind: "enum",
		T: proto3.getEnumType(BackupCodecPolicy$1)
	},
	{
		no: 21,
		name: "packet_trailer_features",
		kind: "enum",
		T: proto3.getEnumType(PacketTrailerFeature),
		repeated: !0
	}
]), DataTrackInfo$1 = /* @__PURE__ */ proto3.makeMessageType("livekit.DataTrackInfo", () => [
	{
		no: 1,
		name: "pub_handle",
		kind: "scalar",
		T: 13
	},
	{
		no: 2,
		name: "sid",
		kind: "scalar",
		T: 9
	},
	{
		no: 3,
		name: "name",
		kind: "scalar",
		T: 9
	},
	{
		no: 4,
		name: "encryption",
		kind: "enum",
		T: proto3.getEnumType(Encryption_Type)
	},
	{
		no: 5,
		name: "frame_encoding",
		kind: "message",
		T: DataTrackFrameEncoding,
		opt: !0
	},
	{
		no: 6,
		name: "schema",
		kind: "message",
		T: DataTrackSchemaId,
		opt: !0
	}
]), DataTrackFrameEncoding = /* @__PURE__ */ proto3.makeMessageType("livekit.DataTrackFrameEncoding", () => [{
	no: 1,
	name: "well_known",
	kind: "enum",
	T: proto3.getEnumType(DataTrackFrameEncoding_WellKnownFrameEncoding),
	oneof: "value"
}, {
	no: 2,
	name: "custom",
	kind: "scalar",
	T: 9,
	oneof: "value"
}]), DataTrackFrameEncoding_WellKnownFrameEncoding = /* @__PURE__ */ proto3.makeEnum("livekit.DataTrackFrameEncoding.WellKnownFrameEncoding", [
	{
		no: 0,
		name: "WELL_KNOWN_FRAME_ENCODING_UNSPECIFIED",
		localName: "UNSPECIFIED"
	},
	{
		no: 1,
		name: "WELL_KNOWN_FRAME_ENCODING_ROS1",
		localName: "ROS1"
	},
	{
		no: 2,
		name: "WELL_KNOWN_FRAME_ENCODING_CDR",
		localName: "CDR"
	},
	{
		no: 3,
		name: "WELL_KNOWN_FRAME_ENCODING_PROTOBUF",
		localName: "PROTOBUF"
	},
	{
		no: 4,
		name: "WELL_KNOWN_FRAME_ENCODING_FLATBUFFER",
		localName: "FLATBUFFER"
	},
	{
		no: 5,
		name: "WELL_KNOWN_FRAME_ENCODING_CBOR",
		localName: "CBOR"
	},
	{
		no: 6,
		name: "WELL_KNOWN_FRAME_ENCODING_MSGPACK",
		localName: "MSGPACK"
	},
	{
		no: 7,
		name: "WELL_KNOWN_FRAME_ENCODING_JSON",
		localName: "JSON"
	}
]), DataTrackSchemaEncoding = /* @__PURE__ */ proto3.makeMessageType("livekit.DataTrackSchemaEncoding", () => [{
	no: 1,
	name: "well_known",
	kind: "enum",
	T: proto3.getEnumType(DataTrackSchemaEncoding_WellKnownSchemaEncoding),
	oneof: "value"
}, {
	no: 2,
	name: "custom",
	kind: "scalar",
	T: 9,
	oneof: "value"
}]), DataTrackSchemaEncoding_WellKnownSchemaEncoding = /* @__PURE__ */ proto3.makeEnum("livekit.DataTrackSchemaEncoding.WellKnownSchemaEncoding", [
	{
		no: 0,
		name: "WELL_KNOWN_SCHEMA_ENCODING_UNSPECIFIED",
		localName: "UNSPECIFIED"
	},
	{
		no: 1,
		name: "WELL_KNOWN_SCHEMA_ENCODING_PROTOBUF",
		localName: "PROTOBUF"
	},
	{
		no: 2,
		name: "WELL_KNOWN_SCHEMA_ENCODING_FLATBUFFER",
		localName: "FLATBUFFER"
	},
	{
		no: 3,
		name: "WELL_KNOWN_SCHEMA_ENCODING_ROS1_MSG",
		localName: "ROS1_MSG"
	},
	{
		no: 4,
		name: "WELL_KNOWN_SCHEMA_ENCODING_ROS2_MSG",
		localName: "ROS2_MSG"
	},
	{
		no: 5,
		name: "WELL_KNOWN_SCHEMA_ENCODING_ROS2_IDL",
		localName: "ROS2_IDL"
	},
	{
		no: 6,
		name: "WELL_KNOWN_SCHEMA_ENCODING_OMG_IDL",
		localName: "OMG_IDL"
	},
	{
		no: 7,
		name: "WELL_KNOWN_SCHEMA_ENCODING_JSON_SCHEMA",
		localName: "JSON_SCHEMA"
	}
]), DataTrackSchemaId = /* @__PURE__ */ proto3.makeMessageType("livekit.DataTrackSchemaId", () => [{
	no: 1,
	name: "name",
	kind: "scalar",
	T: 9
}, {
	no: 2,
	name: "encoding",
	kind: "message",
	T: DataTrackSchemaEncoding
}]), DataTrackSubscriptionOptions = /* @__PURE__ */ proto3.makeMessageType("livekit.DataTrackSubscriptionOptions", () => [{
	no: 1,
	name: "target_fps",
	kind: "scalar",
	T: 13,
	opt: !0
}]), DataBlobKey = /* @__PURE__ */ proto3.makeMessageType("livekit.DataBlobKey", () => [{
	no: 1,
	name: "generic",
	kind: "scalar",
	T: 9,
	oneof: "key"
}, {
	no: 2,
	name: "schema_id",
	kind: "message",
	T: DataTrackSchemaId,
	oneof: "key"
}]), DataBlob = /* @__PURE__ */ proto3.makeMessageType("livekit.DataBlob", () => [{
	no: 1,
	name: "key",
	kind: "message",
	T: DataBlobKey
}, {
	no: 2,
	name: "contents",
	kind: "scalar",
	T: 12
}]), VideoLayer = /* @__PURE__ */ proto3.makeMessageType("livekit.VideoLayer", () => [
	{
		no: 1,
		name: "quality",
		kind: "enum",
		T: proto3.getEnumType(VideoQuality$1)
	},
	{
		no: 2,
		name: "width",
		kind: "scalar",
		T: 13
	},
	{
		no: 3,
		name: "height",
		kind: "scalar",
		T: 13
	},
	{
		no: 4,
		name: "bitrate",
		kind: "scalar",
		T: 13
	},
	{
		no: 5,
		name: "ssrc",
		kind: "scalar",
		T: 13
	},
	{
		no: 6,
		name: "spatial_layer",
		kind: "scalar",
		T: 5
	},
	{
		no: 7,
		name: "rid",
		kind: "scalar",
		T: 9
	},
	{
		no: 8,
		name: "repair_ssrc",
		kind: "scalar",
		T: 13
	}
]), VideoLayer_Mode = /* @__PURE__ */ proto3.makeEnum("livekit.VideoLayer.Mode", [
	{
		no: 0,
		name: "MODE_UNUSED"
	},
	{
		no: 1,
		name: "ONE_SPATIAL_LAYER_PER_STREAM"
	},
	{
		no: 2,
		name: "MULTIPLE_SPATIAL_LAYERS_PER_STREAM"
	},
	{
		no: 3,
		name: "ONE_SPATIAL_LAYER_PER_STREAM_INCOMPLETE_RTCP_SR"
	}
]), DataPacket = /* @__PURE__ */ proto3.makeMessageType("livekit.DataPacket", () => [
	{
		no: 1,
		name: "kind",
		kind: "enum",
		T: proto3.getEnumType(DataPacket_Kind)
	},
	{
		no: 4,
		name: "participant_identity",
		kind: "scalar",
		T: 9
	},
	{
		no: 5,
		name: "destination_identities",
		kind: "scalar",
		T: 9,
		repeated: !0
	},
	{
		no: 2,
		name: "user",
		kind: "message",
		T: UserPacket,
		oneof: "value"
	},
	{
		no: 3,
		name: "speaker",
		kind: "message",
		T: ActiveSpeakerUpdate,
		oneof: "value"
	},
	{
		no: 6,
		name: "sip_dtmf",
		kind: "message",
		T: SipDTMF,
		oneof: "value"
	},
	{
		no: 7,
		name: "transcription",
		kind: "message",
		T: Transcription,
		oneof: "value"
	},
	{
		no: 8,
		name: "metrics",
		kind: "message",
		T: MetricsBatch,
		oneof: "value"
	},
	{
		no: 9,
		name: "chat_message",
		kind: "message",
		T: ChatMessage,
		oneof: "value"
	},
	{
		no: 10,
		name: "rpc_request",
		kind: "message",
		T: RpcRequest,
		oneof: "value"
	},
	{
		no: 11,
		name: "rpc_ack",
		kind: "message",
		T: RpcAck,
		oneof: "value"
	},
	{
		no: 12,
		name: "rpc_response",
		kind: "message",
		T: RpcResponse,
		oneof: "value"
	},
	{
		no: 13,
		name: "stream_header",
		kind: "message",
		T: DataStream_Header,
		oneof: "value"
	},
	{
		no: 14,
		name: "stream_chunk",
		kind: "message",
		T: DataStream_Chunk,
		oneof: "value"
	},
	{
		no: 15,
		name: "stream_trailer",
		kind: "message",
		T: DataStream_Trailer,
		oneof: "value"
	},
	{
		no: 18,
		name: "encrypted_packet",
		kind: "message",
		T: EncryptedPacket,
		oneof: "value"
	},
	{
		no: 16,
		name: "sequence",
		kind: "scalar",
		T: 13
	},
	{
		no: 17,
		name: "participant_sid",
		kind: "scalar",
		T: 9
	}
]), DataPacket_Kind = /* @__PURE__ */ proto3.makeEnum("livekit.DataPacket.Kind", [{
	no: 0,
	name: "RELIABLE"
}, {
	no: 1,
	name: "LOSSY"
}]), EncryptedPacket = /* @__PURE__ */ proto3.makeMessageType("livekit.EncryptedPacket", () => [
	{
		no: 1,
		name: "encryption_type",
		kind: "enum",
		T: proto3.getEnumType(Encryption_Type)
	},
	{
		no: 2,
		name: "iv",
		kind: "scalar",
		T: 12
	},
	{
		no: 3,
		name: "key_index",
		kind: "scalar",
		T: 13
	},
	{
		no: 4,
		name: "encrypted_value",
		kind: "scalar",
		T: 12
	}
]), EncryptedPacketPayload = /* @__PURE__ */ proto3.makeMessageType("livekit.EncryptedPacketPayload", () => [
	{
		no: 1,
		name: "user",
		kind: "message",
		T: UserPacket,
		oneof: "value"
	},
	{
		no: 3,
		name: "chat_message",
		kind: "message",
		T: ChatMessage,
		oneof: "value"
	},
	{
		no: 4,
		name: "rpc_request",
		kind: "message",
		T: RpcRequest,
		oneof: "value"
	},
	{
		no: 5,
		name: "rpc_ack",
		kind: "message",
		T: RpcAck,
		oneof: "value"
	},
	{
		no: 6,
		name: "rpc_response",
		kind: "message",
		T: RpcResponse,
		oneof: "value"
	},
	{
		no: 7,
		name: "stream_header",
		kind: "message",
		T: DataStream_Header,
		oneof: "value"
	},
	{
		no: 8,
		name: "stream_chunk",
		kind: "message",
		T: DataStream_Chunk,
		oneof: "value"
	},
	{
		no: 9,
		name: "stream_trailer",
		kind: "message",
		T: DataStream_Trailer,
		oneof: "value"
	}
]), ActiveSpeakerUpdate = /* @__PURE__ */ proto3.makeMessageType("livekit.ActiveSpeakerUpdate", () => [{
	no: 1,
	name: "speakers",
	kind: "message",
	T: SpeakerInfo,
	repeated: !0
}]), SpeakerInfo = /* @__PURE__ */ proto3.makeMessageType("livekit.SpeakerInfo", () => [
	{
		no: 1,
		name: "sid",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "level",
		kind: "scalar",
		T: 2
	},
	{
		no: 3,
		name: "active",
		kind: "scalar",
		T: 8
	}
]), UserPacket = /* @__PURE__ */ proto3.makeMessageType("livekit.UserPacket", () => [
	{
		no: 1,
		name: "participant_sid",
		kind: "scalar",
		T: 9
	},
	{
		no: 5,
		name: "participant_identity",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "payload",
		kind: "scalar",
		T: 12
	},
	{
		no: 3,
		name: "destination_sids",
		kind: "scalar",
		T: 9,
		repeated: !0
	},
	{
		no: 6,
		name: "destination_identities",
		kind: "scalar",
		T: 9,
		repeated: !0
	},
	{
		no: 4,
		name: "topic",
		kind: "scalar",
		T: 9,
		opt: !0
	},
	{
		no: 8,
		name: "id",
		kind: "scalar",
		T: 9,
		opt: !0
	},
	{
		no: 9,
		name: "start_time",
		kind: "scalar",
		T: 4,
		opt: !0
	},
	{
		no: 10,
		name: "end_time",
		kind: "scalar",
		T: 4,
		opt: !0
	},
	{
		no: 11,
		name: "nonce",
		kind: "scalar",
		T: 12
	}
]), SipDTMF = /* @__PURE__ */ proto3.makeMessageType("livekit.SipDTMF", () => [{
	no: 3,
	name: "code",
	kind: "scalar",
	T: 13
}, {
	no: 4,
	name: "digit",
	kind: "scalar",
	T: 9
}]), Transcription = /* @__PURE__ */ proto3.makeMessageType("livekit.Transcription", () => [
	{
		no: 2,
		name: "transcribed_participant_identity",
		kind: "scalar",
		T: 9
	},
	{
		no: 3,
		name: "track_id",
		kind: "scalar",
		T: 9
	},
	{
		no: 4,
		name: "segments",
		kind: "message",
		T: TranscriptionSegment,
		repeated: !0
	}
]), TranscriptionSegment = /* @__PURE__ */ proto3.makeMessageType("livekit.TranscriptionSegment", () => [
	{
		no: 1,
		name: "id",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "text",
		kind: "scalar",
		T: 9
	},
	{
		no: 3,
		name: "start_time",
		kind: "scalar",
		T: 4
	},
	{
		no: 4,
		name: "end_time",
		kind: "scalar",
		T: 4
	},
	{
		no: 5,
		name: "final",
		kind: "scalar",
		T: 8
	},
	{
		no: 6,
		name: "language",
		kind: "scalar",
		T: 9
	}
]), ChatMessage = /* @__PURE__ */ proto3.makeMessageType("livekit.ChatMessage", () => [
	{
		no: 1,
		name: "id",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "timestamp",
		kind: "scalar",
		T: 3
	},
	{
		no: 3,
		name: "edit_timestamp",
		kind: "scalar",
		T: 3,
		opt: !0
	},
	{
		no: 4,
		name: "message",
		kind: "scalar",
		T: 9
	},
	{
		no: 5,
		name: "deleted",
		kind: "scalar",
		T: 8
	},
	{
		no: 6,
		name: "generated",
		kind: "scalar",
		T: 8
	}
]), RpcRequest = /* @__PURE__ */ proto3.makeMessageType("livekit.RpcRequest", () => [
	{
		no: 1,
		name: "id",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "method",
		kind: "scalar",
		T: 9
	},
	{
		no: 3,
		name: "payload",
		kind: "scalar",
		T: 9
	},
	{
		no: 4,
		name: "response_timeout_ms",
		kind: "scalar",
		T: 13
	},
	{
		no: 5,
		name: "version",
		kind: "scalar",
		T: 13
	},
	{
		no: 6,
		name: "compressed_payload",
		kind: "scalar",
		T: 12
	}
]), RpcAck = /* @__PURE__ */ proto3.makeMessageType("livekit.RpcAck", () => [{
	no: 1,
	name: "request_id",
	kind: "scalar",
	T: 9
}]), RpcResponse = /* @__PURE__ */ proto3.makeMessageType("livekit.RpcResponse", () => [
	{
		no: 1,
		name: "request_id",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "payload",
		kind: "scalar",
		T: 9,
		oneof: "value"
	},
	{
		no: 3,
		name: "error",
		kind: "message",
		T: RpcError$1,
		oneof: "value"
	},
	{
		no: 4,
		name: "compressed_payload",
		kind: "scalar",
		T: 12,
		oneof: "value"
	}
]), RpcError$1 = /* @__PURE__ */ proto3.makeMessageType("livekit.RpcError", () => [
	{
		no: 1,
		name: "code",
		kind: "scalar",
		T: 13
	},
	{
		no: 2,
		name: "message",
		kind: "scalar",
		T: 9
	},
	{
		no: 3,
		name: "data",
		kind: "scalar",
		T: 9
	}
]), ParticipantTracks = /* @__PURE__ */ proto3.makeMessageType("livekit.ParticipantTracks", () => [{
	no: 1,
	name: "participant_sid",
	kind: "scalar",
	T: 9
}, {
	no: 2,
	name: "track_sids",
	kind: "scalar",
	T: 9,
	repeated: !0
}]), ServerInfo = /* @__PURE__ */ proto3.makeMessageType("livekit.ServerInfo", () => [
	{
		no: 1,
		name: "edition",
		kind: "enum",
		T: proto3.getEnumType(ServerInfo_Edition)
	},
	{
		no: 2,
		name: "version",
		kind: "scalar",
		T: 9
	},
	{
		no: 3,
		name: "protocol",
		kind: "scalar",
		T: 5
	},
	{
		no: 4,
		name: "region",
		kind: "scalar",
		T: 9
	},
	{
		no: 5,
		name: "node_id",
		kind: "scalar",
		T: 9
	},
	{
		no: 6,
		name: "debug_info",
		kind: "scalar",
		T: 9
	},
	{
		no: 7,
		name: "agent_protocol",
		kind: "scalar",
		T: 5
	}
]), ServerInfo_Edition = /* @__PURE__ */ proto3.makeEnum("livekit.ServerInfo.Edition", [{
	no: 0,
	name: "Standard"
}, {
	no: 1,
	name: "Cloud"
}]), ClientInfo = /* @__PURE__ */ proto3.makeMessageType("livekit.ClientInfo", () => [
	{
		no: 1,
		name: "sdk",
		kind: "enum",
		T: proto3.getEnumType(ClientInfo_SDK)
	},
	{
		no: 2,
		name: "version",
		kind: "scalar",
		T: 9
	},
	{
		no: 3,
		name: "protocol",
		kind: "scalar",
		T: 5
	},
	{
		no: 4,
		name: "os",
		kind: "scalar",
		T: 9
	},
	{
		no: 5,
		name: "os_version",
		kind: "scalar",
		T: 9
	},
	{
		no: 6,
		name: "device_model",
		kind: "scalar",
		T: 9
	},
	{
		no: 7,
		name: "browser",
		kind: "scalar",
		T: 9
	},
	{
		no: 8,
		name: "browser_version",
		kind: "scalar",
		T: 9
	},
	{
		no: 9,
		name: "address",
		kind: "scalar",
		T: 9
	},
	{
		no: 10,
		name: "network",
		kind: "scalar",
		T: 9
	},
	{
		no: 11,
		name: "other_sdks",
		kind: "scalar",
		T: 9
	},
	{
		no: 12,
		name: "client_protocol",
		kind: "scalar",
		T: 5
	},
	{
		no: 13,
		name: "capabilities",
		kind: "enum",
		T: proto3.getEnumType(ClientInfo_Capability),
		repeated: !0
	}
]), ClientInfo_SDK = /* @__PURE__ */ proto3.makeEnum("livekit.ClientInfo.SDK", [
	{
		no: 0,
		name: "UNKNOWN"
	},
	{
		no: 1,
		name: "JS"
	},
	{
		no: 2,
		name: "SWIFT"
	},
	{
		no: 3,
		name: "ANDROID"
	},
	{
		no: 4,
		name: "FLUTTER"
	},
	{
		no: 5,
		name: "GO"
	},
	{
		no: 6,
		name: "UNITY"
	},
	{
		no: 7,
		name: "REACT_NATIVE"
	},
	{
		no: 8,
		name: "RUST"
	},
	{
		no: 9,
		name: "PYTHON"
	},
	{
		no: 10,
		name: "CPP"
	},
	{
		no: 11,
		name: "UNITY_WEB"
	},
	{
		no: 12,
		name: "NODE"
	},
	{
		no: 13,
		name: "UNREAL"
	},
	{
		no: 14,
		name: "ESP32"
	},
	{
		no: 15,
		name: "DOTNET"
	}
]), ClientInfo_Capability = /* @__PURE__ */ proto3.makeEnum("livekit.ClientInfo.Capability", [
	{
		no: 0,
		name: "CAP_UNUSED"
	},
	{
		no: 1,
		name: "CAP_PACKET_TRAILER"
	},
	{
		no: 2,
		name: "CAP_COMPRESSION_DEFLATE_RAW"
	}
]), ClientConfiguration = /* @__PURE__ */ proto3.makeMessageType("livekit.ClientConfiguration", () => [
	{
		no: 1,
		name: "video",
		kind: "message",
		T: VideoConfiguration
	},
	{
		no: 2,
		name: "screen",
		kind: "message",
		T: VideoConfiguration
	},
	{
		no: 3,
		name: "resume_connection",
		kind: "enum",
		T: proto3.getEnumType(ClientConfigSetting)
	},
	{
		no: 4,
		name: "disabled_codecs",
		kind: "message",
		T: DisabledCodecs
	},
	{
		no: 5,
		name: "force_relay",
		kind: "enum",
		T: proto3.getEnumType(ClientConfigSetting)
	}
]), VideoConfiguration = /* @__PURE__ */ proto3.makeMessageType("livekit.VideoConfiguration", () => [{
	no: 1,
	name: "hardware_encoder",
	kind: "enum",
	T: proto3.getEnumType(ClientConfigSetting)
}]), DisabledCodecs = /* @__PURE__ */ proto3.makeMessageType("livekit.DisabledCodecs", () => [{
	no: 1,
	name: "codecs",
	kind: "message",
	T: Codec,
	repeated: !0
}, {
	no: 2,
	name: "publish",
	kind: "message",
	T: Codec,
	repeated: !0
}]), TimedVersion = /* @__PURE__ */ proto3.makeMessageType("livekit.TimedVersion", () => [{
	no: 1,
	name: "unix_micro",
	kind: "scalar",
	T: 3
}, {
	no: 2,
	name: "ticks",
	kind: "scalar",
	T: 5
}]), DataStream_OperationType = /* @__PURE__ */ proto3.makeEnum("livekit.DataStream.OperationType", [
	{
		no: 0,
		name: "CREATE"
	},
	{
		no: 1,
		name: "UPDATE"
	},
	{
		no: 2,
		name: "DELETE"
	},
	{
		no: 3,
		name: "REACTION"
	}
]), DataStream_CompressionType = /* @__PURE__ */ proto3.makeEnum("livekit.DataStream.CompressionType", [{
	no: 0,
	name: "NONE"
}, {
	no: 1,
	name: "DEFLATE_RAW"
}]), DataStream_TextHeader = /* @__PURE__ */ proto3.makeMessageType("livekit.DataStream.TextHeader", () => [
	{
		no: 1,
		name: "operation_type",
		kind: "enum",
		T: proto3.getEnumType(DataStream_OperationType)
	},
	{
		no: 2,
		name: "version",
		kind: "scalar",
		T: 5
	},
	{
		no: 3,
		name: "reply_to_stream_id",
		kind: "scalar",
		T: 9
	},
	{
		no: 4,
		name: "attached_stream_ids",
		kind: "scalar",
		T: 9,
		repeated: !0
	},
	{
		no: 5,
		name: "generated",
		kind: "scalar",
		T: 8
	}
], { localName: "DataStream_TextHeader" }), DataStream_ByteHeader = /* @__PURE__ */ proto3.makeMessageType("livekit.DataStream.ByteHeader", () => [{
	no: 1,
	name: "name",
	kind: "scalar",
	T: 9
}], { localName: "DataStream_ByteHeader" }), DataStream_Header = /* @__PURE__ */ proto3.makeMessageType("livekit.DataStream.Header", () => [
	{
		no: 1,
		name: "stream_id",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "timestamp",
		kind: "scalar",
		T: 3
	},
	{
		no: 3,
		name: "topic",
		kind: "scalar",
		T: 9
	},
	{
		no: 4,
		name: "mime_type",
		kind: "scalar",
		T: 9
	},
	{
		no: 5,
		name: "total_length",
		kind: "scalar",
		T: 4,
		opt: !0
	},
	{
		no: 7,
		name: "encryption_type",
		kind: "enum",
		T: proto3.getEnumType(Encryption_Type)
	},
	{
		no: 8,
		name: "attributes",
		kind: "map",
		K: 9,
		V: {
			kind: "scalar",
			T: 9
		}
	},
	{
		no: 9,
		name: "text_header",
		kind: "message",
		T: DataStream_TextHeader,
		oneof: "content_header"
	},
	{
		no: 10,
		name: "byte_header",
		kind: "message",
		T: DataStream_ByteHeader,
		oneof: "content_header"
	},
	{
		no: 11,
		name: "inline_content",
		kind: "scalar",
		T: 12,
		opt: !0
	},
	{
		no: 12,
		name: "compression",
		kind: "enum",
		T: proto3.getEnumType(DataStream_CompressionType)
	}
], { localName: "DataStream_Header" }), DataStream_Chunk = /* @__PURE__ */ proto3.makeMessageType("livekit.DataStream.Chunk", () => [
	{
		no: 1,
		name: "stream_id",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "chunk_index",
		kind: "scalar",
		T: 4
	},
	{
		no: 3,
		name: "content",
		kind: "scalar",
		T: 12
	},
	{
		no: 4,
		name: "version",
		kind: "scalar",
		T: 5
	},
	{
		no: 5,
		name: "iv",
		kind: "scalar",
		T: 12,
		opt: !0
	}
], { localName: "DataStream_Chunk" }), DataStream_Trailer = /* @__PURE__ */ proto3.makeMessageType("livekit.DataStream.Trailer", () => [
	{
		no: 1,
		name: "stream_id",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "reason",
		kind: "scalar",
		T: 9
	},
	{
		no: 3,
		name: "attributes",
		kind: "map",
		K: 9,
		V: {
			kind: "scalar",
			T: 9
		}
	}
], { localName: "DataStream_Trailer" }), SubscribedAudioCodec = /* @__PURE__ */ proto3.makeMessageType("livekit.SubscribedAudioCodec", () => [{
	no: 1,
	name: "codec",
	kind: "scalar",
	T: 9
}, {
	no: 2,
	name: "enabled",
	kind: "scalar",
	T: 8
}]), SignalTarget = /* @__PURE__ */ proto3.makeEnum("livekit.SignalTarget", [{
	no: 0,
	name: "PUBLISHER"
}, {
	no: 1,
	name: "SUBSCRIBER"
}]), StreamState = /* @__PURE__ */ proto3.makeEnum("livekit.StreamState", [{
	no: 0,
	name: "ACTIVE"
}, {
	no: 1,
	name: "PAUSED"
}]), CandidateProtocol = /* @__PURE__ */ proto3.makeEnum("livekit.CandidateProtocol", [
	{
		no: 0,
		name: "UDP"
	},
	{
		no: 1,
		name: "TCP"
	},
	{
		no: 2,
		name: "TLS"
	}
]), SignalRequest = /* @__PURE__ */ proto3.makeMessageType("livekit.SignalRequest", () => [
	{
		no: 1,
		name: "offer",
		kind: "message",
		T: SessionDescription,
		oneof: "message"
	},
	{
		no: 2,
		name: "answer",
		kind: "message",
		T: SessionDescription,
		oneof: "message"
	},
	{
		no: 3,
		name: "trickle",
		kind: "message",
		T: TrickleRequest,
		oneof: "message"
	},
	{
		no: 4,
		name: "add_track",
		kind: "message",
		T: AddTrackRequest,
		oneof: "message"
	},
	{
		no: 5,
		name: "mute",
		kind: "message",
		T: MuteTrackRequest,
		oneof: "message"
	},
	{
		no: 6,
		name: "subscription",
		kind: "message",
		T: UpdateSubscription,
		oneof: "message"
	},
	{
		no: 7,
		name: "track_setting",
		kind: "message",
		T: UpdateTrackSettings,
		oneof: "message"
	},
	{
		no: 8,
		name: "leave",
		kind: "message",
		T: LeaveRequest,
		oneof: "message"
	},
	{
		no: 10,
		name: "update_layers",
		kind: "message",
		T: UpdateVideoLayers,
		oneof: "message"
	},
	{
		no: 11,
		name: "subscription_permission",
		kind: "message",
		T: SubscriptionPermission,
		oneof: "message"
	},
	{
		no: 12,
		name: "sync_state",
		kind: "message",
		T: SyncState,
		oneof: "message"
	},
	{
		no: 13,
		name: "simulate",
		kind: "message",
		T: SimulateScenario,
		oneof: "message"
	},
	{
		no: 14,
		name: "ping",
		kind: "scalar",
		T: 3,
		oneof: "message"
	},
	{
		no: 15,
		name: "update_metadata",
		kind: "message",
		T: UpdateParticipantMetadata,
		oneof: "message"
	},
	{
		no: 16,
		name: "ping_req",
		kind: "message",
		T: Ping,
		oneof: "message"
	},
	{
		no: 17,
		name: "update_audio_track",
		kind: "message",
		T: UpdateLocalAudioTrack,
		oneof: "message"
	},
	{
		no: 18,
		name: "update_video_track",
		kind: "message",
		T: UpdateLocalVideoTrack,
		oneof: "message"
	},
	{
		no: 19,
		name: "publish_data_track_request",
		kind: "message",
		T: PublishDataTrackRequest,
		oneof: "message"
	},
	{
		no: 20,
		name: "unpublish_data_track_request",
		kind: "message",
		T: UnpublishDataTrackRequest,
		oneof: "message"
	},
	{
		no: 21,
		name: "update_data_subscription",
		kind: "message",
		T: UpdateDataSubscription,
		oneof: "message"
	},
	{
		no: 22,
		name: "store_data_blob_request",
		kind: "message",
		T: StoreDataBlobRequest,
		oneof: "message"
	},
	{
		no: 23,
		name: "get_data_blob_request",
		kind: "message",
		T: GetDataBlobRequest,
		oneof: "message"
	}
]), SignalResponse = /* @__PURE__ */ proto3.makeMessageType("livekit.SignalResponse", () => [
	{
		no: 1,
		name: "join",
		kind: "message",
		T: JoinResponse,
		oneof: "message"
	},
	{
		no: 2,
		name: "answer",
		kind: "message",
		T: SessionDescription,
		oneof: "message"
	},
	{
		no: 3,
		name: "offer",
		kind: "message",
		T: SessionDescription,
		oneof: "message"
	},
	{
		no: 4,
		name: "trickle",
		kind: "message",
		T: TrickleRequest,
		oneof: "message"
	},
	{
		no: 5,
		name: "update",
		kind: "message",
		T: ParticipantUpdate,
		oneof: "message"
	},
	{
		no: 6,
		name: "track_published",
		kind: "message",
		T: TrackPublishedResponse,
		oneof: "message"
	},
	{
		no: 8,
		name: "leave",
		kind: "message",
		T: LeaveRequest,
		oneof: "message"
	},
	{
		no: 9,
		name: "mute",
		kind: "message",
		T: MuteTrackRequest,
		oneof: "message"
	},
	{
		no: 10,
		name: "speakers_changed",
		kind: "message",
		T: SpeakersChanged,
		oneof: "message"
	},
	{
		no: 11,
		name: "room_update",
		kind: "message",
		T: RoomUpdate,
		oneof: "message"
	},
	{
		no: 12,
		name: "connection_quality",
		kind: "message",
		T: ConnectionQualityUpdate,
		oneof: "message"
	},
	{
		no: 13,
		name: "stream_state_update",
		kind: "message",
		T: StreamStateUpdate,
		oneof: "message"
	},
	{
		no: 14,
		name: "subscribed_quality_update",
		kind: "message",
		T: SubscribedQualityUpdate,
		oneof: "message"
	},
	{
		no: 15,
		name: "subscription_permission_update",
		kind: "message",
		T: SubscriptionPermissionUpdate,
		oneof: "message"
	},
	{
		no: 16,
		name: "refresh_token",
		kind: "scalar",
		T: 9,
		oneof: "message"
	},
	{
		no: 17,
		name: "track_unpublished",
		kind: "message",
		T: TrackUnpublishedResponse,
		oneof: "message"
	},
	{
		no: 18,
		name: "pong",
		kind: "scalar",
		T: 3,
		oneof: "message"
	},
	{
		no: 19,
		name: "reconnect",
		kind: "message",
		T: ReconnectResponse,
		oneof: "message"
	},
	{
		no: 20,
		name: "pong_resp",
		kind: "message",
		T: Pong,
		oneof: "message"
	},
	{
		no: 21,
		name: "subscription_response",
		kind: "message",
		T: SubscriptionResponse,
		oneof: "message"
	},
	{
		no: 22,
		name: "request_response",
		kind: "message",
		T: RequestResponse,
		oneof: "message"
	},
	{
		no: 23,
		name: "track_subscribed",
		kind: "message",
		T: TrackSubscribed,
		oneof: "message"
	},
	{
		no: 24,
		name: "room_moved",
		kind: "message",
		T: RoomMovedResponse,
		oneof: "message"
	},
	{
		no: 25,
		name: "media_sections_requirement",
		kind: "message",
		T: MediaSectionsRequirement,
		oneof: "message"
	},
	{
		no: 26,
		name: "subscribed_audio_codec_update",
		kind: "message",
		T: SubscribedAudioCodecUpdate,
		oneof: "message"
	},
	{
		no: 27,
		name: "publish_data_track_response",
		kind: "message",
		T: PublishDataTrackResponse,
		oneof: "message"
	},
	{
		no: 28,
		name: "unpublish_data_track_response",
		kind: "message",
		T: UnpublishDataTrackResponse,
		oneof: "message"
	},
	{
		no: 29,
		name: "data_track_subscriber_handles",
		kind: "message",
		T: DataTrackSubscriberHandles,
		oneof: "message"
	},
	{
		no: 30,
		name: "store_data_blob_response",
		kind: "message",
		T: StoreDataBlobResponse,
		oneof: "message"
	},
	{
		no: 31,
		name: "get_data_blob_response",
		kind: "message",
		T: GetDataBlobResponse,
		oneof: "message"
	}
]), SimulcastCodec = /* @__PURE__ */ proto3.makeMessageType("livekit.SimulcastCodec", () => [
	{
		no: 1,
		name: "codec",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "cid",
		kind: "scalar",
		T: 9
	},
	{
		no: 4,
		name: "layers",
		kind: "message",
		T: VideoLayer,
		repeated: !0
	},
	{
		no: 5,
		name: "video_layer_mode",
		kind: "enum",
		T: proto3.getEnumType(VideoLayer_Mode)
	}
]), AddTrackRequest = /* @__PURE__ */ proto3.makeMessageType("livekit.AddTrackRequest", () => [
	{
		no: 1,
		name: "cid",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "name",
		kind: "scalar",
		T: 9
	},
	{
		no: 3,
		name: "type",
		kind: "enum",
		T: proto3.getEnumType(TrackType)
	},
	{
		no: 4,
		name: "width",
		kind: "scalar",
		T: 13
	},
	{
		no: 5,
		name: "height",
		kind: "scalar",
		T: 13
	},
	{
		no: 6,
		name: "muted",
		kind: "scalar",
		T: 8
	},
	{
		no: 7,
		name: "disable_dtx",
		kind: "scalar",
		T: 8
	},
	{
		no: 8,
		name: "source",
		kind: "enum",
		T: proto3.getEnumType(TrackSource)
	},
	{
		no: 9,
		name: "layers",
		kind: "message",
		T: VideoLayer,
		repeated: !0
	},
	{
		no: 10,
		name: "simulcast_codecs",
		kind: "message",
		T: SimulcastCodec,
		repeated: !0
	},
	{
		no: 11,
		name: "sid",
		kind: "scalar",
		T: 9
	},
	{
		no: 12,
		name: "stereo",
		kind: "scalar",
		T: 8
	},
	{
		no: 13,
		name: "disable_red",
		kind: "scalar",
		T: 8
	},
	{
		no: 14,
		name: "encryption",
		kind: "enum",
		T: proto3.getEnumType(Encryption_Type)
	},
	{
		no: 15,
		name: "stream",
		kind: "scalar",
		T: 9
	},
	{
		no: 16,
		name: "backup_codec_policy",
		kind: "enum",
		T: proto3.getEnumType(BackupCodecPolicy$1)
	},
	{
		no: 17,
		name: "audio_features",
		kind: "enum",
		T: proto3.getEnumType(AudioTrackFeature),
		repeated: !0
	},
	{
		no: 18,
		name: "packet_trailer_features",
		kind: "enum",
		T: proto3.getEnumType(PacketTrailerFeature),
		repeated: !0
	}
]), PublishDataTrackRequest = /* @__PURE__ */ proto3.makeMessageType("livekit.PublishDataTrackRequest", () => [
	{
		no: 1,
		name: "pub_handle",
		kind: "scalar",
		T: 13
	},
	{
		no: 2,
		name: "name",
		kind: "scalar",
		T: 9
	},
	{
		no: 3,
		name: "encryption",
		kind: "enum",
		T: proto3.getEnumType(Encryption_Type)
	},
	{
		no: 4,
		name: "frame_encoding",
		kind: "message",
		T: DataTrackFrameEncoding,
		opt: !0
	},
	{
		no: 5,
		name: "schema",
		kind: "message",
		T: DataTrackSchemaId,
		opt: !0
	}
]), PublishDataTrackResponse = /* @__PURE__ */ proto3.makeMessageType("livekit.PublishDataTrackResponse", () => [{
	no: 1,
	name: "info",
	kind: "message",
	T: DataTrackInfo$1
}]), UnpublishDataTrackRequest = /* @__PURE__ */ proto3.makeMessageType("livekit.UnpublishDataTrackRequest", () => [{
	no: 1,
	name: "pub_handle",
	kind: "scalar",
	T: 13
}]), UnpublishDataTrackResponse = /* @__PURE__ */ proto3.makeMessageType("livekit.UnpublishDataTrackResponse", () => [{
	no: 1,
	name: "info",
	kind: "message",
	T: DataTrackInfo$1
}]), DataTrackSubscriberHandles = /* @__PURE__ */ proto3.makeMessageType("livekit.DataTrackSubscriberHandles", () => [{
	no: 1,
	name: "sub_handles",
	kind: "map",
	K: 13,
	V: {
		kind: "message",
		T: DataTrackSubscriberHandles_PublishedDataTrack
	}
}]), DataTrackSubscriberHandles_PublishedDataTrack = /* @__PURE__ */ proto3.makeMessageType("livekit.DataTrackSubscriberHandles.PublishedDataTrack", () => [
	{
		no: 1,
		name: "publisher_identity",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "publisher_sid",
		kind: "scalar",
		T: 9
	},
	{
		no: 3,
		name: "track_sid",
		kind: "scalar",
		T: 9
	}
], { localName: "DataTrackSubscriberHandles_PublishedDataTrack" }), TrickleRequest = /* @__PURE__ */ proto3.makeMessageType("livekit.TrickleRequest", () => [
	{
		no: 1,
		name: "candidateInit",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "target",
		kind: "enum",
		T: proto3.getEnumType(SignalTarget)
	},
	{
		no: 3,
		name: "final",
		kind: "scalar",
		T: 8
	}
]), MuteTrackRequest = /* @__PURE__ */ proto3.makeMessageType("livekit.MuteTrackRequest", () => [{
	no: 1,
	name: "sid",
	kind: "scalar",
	T: 9
}, {
	no: 2,
	name: "muted",
	kind: "scalar",
	T: 8
}]), JoinResponse = /* @__PURE__ */ proto3.makeMessageType("livekit.JoinResponse", () => [
	{
		no: 1,
		name: "room",
		kind: "message",
		T: Room$1
	},
	{
		no: 2,
		name: "participant",
		kind: "message",
		T: ParticipantInfo
	},
	{
		no: 3,
		name: "other_participants",
		kind: "message",
		T: ParticipantInfo,
		repeated: !0
	},
	{
		no: 4,
		name: "server_version",
		kind: "scalar",
		T: 9
	},
	{
		no: 5,
		name: "ice_servers",
		kind: "message",
		T: ICEServer,
		repeated: !0
	},
	{
		no: 6,
		name: "subscriber_primary",
		kind: "scalar",
		T: 8
	},
	{
		no: 7,
		name: "alternative_url",
		kind: "scalar",
		T: 9
	},
	{
		no: 8,
		name: "client_configuration",
		kind: "message",
		T: ClientConfiguration
	},
	{
		no: 9,
		name: "server_region",
		kind: "scalar",
		T: 9
	},
	{
		no: 10,
		name: "ping_timeout",
		kind: "scalar",
		T: 5
	},
	{
		no: 11,
		name: "ping_interval",
		kind: "scalar",
		T: 5
	},
	{
		no: 12,
		name: "server_info",
		kind: "message",
		T: ServerInfo
	},
	{
		no: 13,
		name: "sif_trailer",
		kind: "scalar",
		T: 12
	},
	{
		no: 14,
		name: "enabled_publish_codecs",
		kind: "message",
		T: Codec,
		repeated: !0
	},
	{
		no: 15,
		name: "fast_publish",
		kind: "scalar",
		T: 8
	}
]), ReconnectResponse = /* @__PURE__ */ proto3.makeMessageType("livekit.ReconnectResponse", () => [
	{
		no: 1,
		name: "ice_servers",
		kind: "message",
		T: ICEServer,
		repeated: !0
	},
	{
		no: 2,
		name: "client_configuration",
		kind: "message",
		T: ClientConfiguration
	},
	{
		no: 3,
		name: "server_info",
		kind: "message",
		T: ServerInfo
	},
	{
		no: 4,
		name: "last_message_seq",
		kind: "scalar",
		T: 13
	}
]), TrackPublishedResponse = /* @__PURE__ */ proto3.makeMessageType("livekit.TrackPublishedResponse", () => [{
	no: 1,
	name: "cid",
	kind: "scalar",
	T: 9
}, {
	no: 2,
	name: "track",
	kind: "message",
	T: TrackInfo
}]), TrackUnpublishedResponse = /* @__PURE__ */ proto3.makeMessageType("livekit.TrackUnpublishedResponse", () => [{
	no: 1,
	name: "track_sid",
	kind: "scalar",
	T: 9
}]), SessionDescription = /* @__PURE__ */ proto3.makeMessageType("livekit.SessionDescription", () => [
	{
		no: 1,
		name: "type",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "sdp",
		kind: "scalar",
		T: 9
	},
	{
		no: 3,
		name: "id",
		kind: "scalar",
		T: 13
	},
	{
		no: 4,
		name: "mid_to_track_id",
		kind: "map",
		K: 9,
		V: {
			kind: "scalar",
			T: 9
		}
	}
]), ParticipantUpdate = /* @__PURE__ */ proto3.makeMessageType("livekit.ParticipantUpdate", () => [{
	no: 1,
	name: "participants",
	kind: "message",
	T: ParticipantInfo,
	repeated: !0
}]), UpdateSubscription = /* @__PURE__ */ proto3.makeMessageType("livekit.UpdateSubscription", () => [
	{
		no: 1,
		name: "track_sids",
		kind: "scalar",
		T: 9,
		repeated: !0
	},
	{
		no: 2,
		name: "subscribe",
		kind: "scalar",
		T: 8
	},
	{
		no: 3,
		name: "participant_tracks",
		kind: "message",
		T: ParticipantTracks,
		repeated: !0
	}
]), UpdateDataSubscription = /* @__PURE__ */ proto3.makeMessageType("livekit.UpdateDataSubscription", () => [{
	no: 1,
	name: "updates",
	kind: "message",
	T: UpdateDataSubscription_Update,
	repeated: !0
}]), UpdateDataSubscription_Update = /* @__PURE__ */ proto3.makeMessageType("livekit.UpdateDataSubscription.Update", () => [
	{
		no: 1,
		name: "track_sid",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "subscribe",
		kind: "scalar",
		T: 8
	},
	{
		no: 3,
		name: "options",
		kind: "message",
		T: DataTrackSubscriptionOptions
	}
], { localName: "UpdateDataSubscription_Update" }), StoreDataBlobRequest = /* @__PURE__ */ proto3.makeMessageType("livekit.StoreDataBlobRequest", () => [{
	no: 1,
	name: "request_id",
	kind: "scalar",
	T: 13
}, {
	no: 2,
	name: "blob",
	kind: "message",
	T: DataBlob
}]), StoreDataBlobResponse = /* @__PURE__ */ proto3.makeMessageType("livekit.StoreDataBlobResponse", () => [{
	no: 1,
	name: "request_id",
	kind: "scalar",
	T: 13
}, {
	no: 2,
	name: "key",
	kind: "message",
	T: DataBlobKey
}]), GetDataBlobRequest = /* @__PURE__ */ proto3.makeMessageType("livekit.GetDataBlobRequest", () => [
	{
		no: 1,
		name: "request_id",
		kind: "scalar",
		T: 13
	},
	{
		no: 2,
		name: "participant_identity",
		kind: "scalar",
		T: 9
	},
	{
		no: 3,
		name: "key",
		kind: "message",
		T: DataBlobKey
	}
]), GetDataBlobResponse = /* @__PURE__ */ proto3.makeMessageType("livekit.GetDataBlobResponse", () => [{
	no: 1,
	name: "request_id",
	kind: "scalar",
	T: 13
}, {
	no: 2,
	name: "blob",
	kind: "message",
	T: DataBlob
}]), UpdateTrackSettings = /* @__PURE__ */ proto3.makeMessageType("livekit.UpdateTrackSettings", () => [
	{
		no: 1,
		name: "track_sids",
		kind: "scalar",
		T: 9,
		repeated: !0
	},
	{
		no: 3,
		name: "disabled",
		kind: "scalar",
		T: 8
	},
	{
		no: 4,
		name: "quality",
		kind: "enum",
		T: proto3.getEnumType(VideoQuality$1)
	},
	{
		no: 5,
		name: "width",
		kind: "scalar",
		T: 13
	},
	{
		no: 6,
		name: "height",
		kind: "scalar",
		T: 13
	},
	{
		no: 7,
		name: "fps",
		kind: "scalar",
		T: 13
	},
	{
		no: 8,
		name: "priority",
		kind: "scalar",
		T: 13
	}
]), UpdateLocalAudioTrack = /* @__PURE__ */ proto3.makeMessageType("livekit.UpdateLocalAudioTrack", () => [{
	no: 1,
	name: "track_sid",
	kind: "scalar",
	T: 9
}, {
	no: 2,
	name: "features",
	kind: "enum",
	T: proto3.getEnumType(AudioTrackFeature),
	repeated: !0
}]), UpdateLocalVideoTrack = /* @__PURE__ */ proto3.makeMessageType("livekit.UpdateLocalVideoTrack", () => [
	{
		no: 1,
		name: "track_sid",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "width",
		kind: "scalar",
		T: 13
	},
	{
		no: 3,
		name: "height",
		kind: "scalar",
		T: 13
	}
]), LeaveRequest = /* @__PURE__ */ proto3.makeMessageType("livekit.LeaveRequest", () => [
	{
		no: 1,
		name: "can_reconnect",
		kind: "scalar",
		T: 8
	},
	{
		no: 2,
		name: "reason",
		kind: "enum",
		T: proto3.getEnumType(DisconnectReason)
	},
	{
		no: 3,
		name: "action",
		kind: "enum",
		T: proto3.getEnumType(LeaveRequest_Action)
	},
	{
		no: 4,
		name: "regions",
		kind: "message",
		T: RegionSettings
	}
]), LeaveRequest_Action = /* @__PURE__ */ proto3.makeEnum("livekit.LeaveRequest.Action", [
	{
		no: 0,
		name: "DISCONNECT"
	},
	{
		no: 1,
		name: "RESUME"
	},
	{
		no: 2,
		name: "RECONNECT"
	}
]), UpdateVideoLayers = /* @__PURE__ */ proto3.makeMessageType("livekit.UpdateVideoLayers", () => [{
	no: 1,
	name: "track_sid",
	kind: "scalar",
	T: 9
}, {
	no: 2,
	name: "layers",
	kind: "message",
	T: VideoLayer,
	repeated: !0
}]), UpdateParticipantMetadata = /* @__PURE__ */ proto3.makeMessageType("livekit.UpdateParticipantMetadata", () => [
	{
		no: 1,
		name: "metadata",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "name",
		kind: "scalar",
		T: 9
	},
	{
		no: 3,
		name: "attributes",
		kind: "map",
		K: 9,
		V: {
			kind: "scalar",
			T: 9
		}
	},
	{
		no: 4,
		name: "request_id",
		kind: "scalar",
		T: 13
	}
]), ICEServer = /* @__PURE__ */ proto3.makeMessageType("livekit.ICEServer", () => [
	{
		no: 1,
		name: "urls",
		kind: "scalar",
		T: 9,
		repeated: !0
	},
	{
		no: 2,
		name: "username",
		kind: "scalar",
		T: 9
	},
	{
		no: 3,
		name: "credential",
		kind: "scalar",
		T: 9
	}
]), SpeakersChanged = /* @__PURE__ */ proto3.makeMessageType("livekit.SpeakersChanged", () => [{
	no: 1,
	name: "speakers",
	kind: "message",
	T: SpeakerInfo,
	repeated: !0
}]), RoomUpdate = /* @__PURE__ */ proto3.makeMessageType("livekit.RoomUpdate", () => [{
	no: 1,
	name: "room",
	kind: "message",
	T: Room$1
}]), ConnectionQualityInfo = /* @__PURE__ */ proto3.makeMessageType("livekit.ConnectionQualityInfo", () => [
	{
		no: 1,
		name: "participant_sid",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "quality",
		kind: "enum",
		T: proto3.getEnumType(ConnectionQuality$1)
	},
	{
		no: 3,
		name: "score",
		kind: "scalar",
		T: 2
	}
]), ConnectionQualityUpdate = /* @__PURE__ */ proto3.makeMessageType("livekit.ConnectionQualityUpdate", () => [{
	no: 1,
	name: "updates",
	kind: "message",
	T: ConnectionQualityInfo,
	repeated: !0
}]), StreamStateInfo = /* @__PURE__ */ proto3.makeMessageType("livekit.StreamStateInfo", () => [
	{
		no: 1,
		name: "participant_sid",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "track_sid",
		kind: "scalar",
		T: 9
	},
	{
		no: 3,
		name: "state",
		kind: "enum",
		T: proto3.getEnumType(StreamState)
	}
]), StreamStateUpdate = /* @__PURE__ */ proto3.makeMessageType("livekit.StreamStateUpdate", () => [{
	no: 1,
	name: "stream_states",
	kind: "message",
	T: StreamStateInfo,
	repeated: !0
}]), SubscribedQuality = /* @__PURE__ */ proto3.makeMessageType("livekit.SubscribedQuality", () => [{
	no: 1,
	name: "quality",
	kind: "enum",
	T: proto3.getEnumType(VideoQuality$1)
}, {
	no: 2,
	name: "enabled",
	kind: "scalar",
	T: 8
}]), SubscribedCodec = /* @__PURE__ */ proto3.makeMessageType("livekit.SubscribedCodec", () => [{
	no: 1,
	name: "codec",
	kind: "scalar",
	T: 9
}, {
	no: 2,
	name: "qualities",
	kind: "message",
	T: SubscribedQuality,
	repeated: !0
}]), SubscribedQualityUpdate = /* @__PURE__ */ proto3.makeMessageType("livekit.SubscribedQualityUpdate", () => [
	{
		no: 1,
		name: "track_sid",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "subscribed_qualities",
		kind: "message",
		T: SubscribedQuality,
		repeated: !0
	},
	{
		no: 3,
		name: "subscribed_codecs",
		kind: "message",
		T: SubscribedCodec,
		repeated: !0
	}
]), SubscribedAudioCodecUpdate = /* @__PURE__ */ proto3.makeMessageType("livekit.SubscribedAudioCodecUpdate", () => [{
	no: 1,
	name: "track_sid",
	kind: "scalar",
	T: 9
}, {
	no: 2,
	name: "subscribed_audio_codecs",
	kind: "message",
	T: SubscribedAudioCodec,
	repeated: !0
}]), TrackPermission = /* @__PURE__ */ proto3.makeMessageType("livekit.TrackPermission", () => [
	{
		no: 1,
		name: "participant_sid",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "all_tracks",
		kind: "scalar",
		T: 8
	},
	{
		no: 3,
		name: "track_sids",
		kind: "scalar",
		T: 9,
		repeated: !0
	},
	{
		no: 4,
		name: "participant_identity",
		kind: "scalar",
		T: 9
	}
]), SubscriptionPermission = /* @__PURE__ */ proto3.makeMessageType("livekit.SubscriptionPermission", () => [{
	no: 1,
	name: "all_participants",
	kind: "scalar",
	T: 8
}, {
	no: 2,
	name: "track_permissions",
	kind: "message",
	T: TrackPermission,
	repeated: !0
}]), SubscriptionPermissionUpdate = /* @__PURE__ */ proto3.makeMessageType("livekit.SubscriptionPermissionUpdate", () => [
	{
		no: 1,
		name: "participant_sid",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "track_sid",
		kind: "scalar",
		T: 9
	},
	{
		no: 3,
		name: "allowed",
		kind: "scalar",
		T: 8
	}
]), RoomMovedResponse = /* @__PURE__ */ proto3.makeMessageType("livekit.RoomMovedResponse", () => [
	{
		no: 1,
		name: "room",
		kind: "message",
		T: Room$1
	},
	{
		no: 2,
		name: "token",
		kind: "scalar",
		T: 9
	},
	{
		no: 3,
		name: "participant",
		kind: "message",
		T: ParticipantInfo
	},
	{
		no: 4,
		name: "other_participants",
		kind: "message",
		T: ParticipantInfo,
		repeated: !0
	}
]), SyncState = /* @__PURE__ */ proto3.makeMessageType("livekit.SyncState", () => [
	{
		no: 1,
		name: "answer",
		kind: "message",
		T: SessionDescription
	},
	{
		no: 2,
		name: "subscription",
		kind: "message",
		T: UpdateSubscription
	},
	{
		no: 3,
		name: "publish_tracks",
		kind: "message",
		T: TrackPublishedResponse,
		repeated: !0
	},
	{
		no: 4,
		name: "data_channels",
		kind: "message",
		T: DataChannelInfo,
		repeated: !0
	},
	{
		no: 5,
		name: "offer",
		kind: "message",
		T: SessionDescription
	},
	{
		no: 6,
		name: "track_sids_disabled",
		kind: "scalar",
		T: 9,
		repeated: !0
	},
	{
		no: 7,
		name: "datachannel_receive_states",
		kind: "message",
		T: DataChannelReceiveState,
		repeated: !0
	},
	{
		no: 8,
		name: "publish_data_tracks",
		kind: "message",
		T: PublishDataTrackResponse,
		repeated: !0
	},
	{
		no: 9,
		name: "data_subscription",
		kind: "message",
		T: UpdateDataSubscription
	}
]), DataChannelReceiveState = /* @__PURE__ */ proto3.makeMessageType("livekit.DataChannelReceiveState", () => [{
	no: 1,
	name: "publisher_sid",
	kind: "scalar",
	T: 9
}, {
	no: 2,
	name: "last_seq",
	kind: "scalar",
	T: 13
}]), DataChannelInfo = /* @__PURE__ */ proto3.makeMessageType("livekit.DataChannelInfo", () => [
	{
		no: 1,
		name: "label",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "id",
		kind: "scalar",
		T: 13
	},
	{
		no: 3,
		name: "target",
		kind: "enum",
		T: proto3.getEnumType(SignalTarget)
	}
]), SimulateScenario = /* @__PURE__ */ proto3.makeMessageType("livekit.SimulateScenario", () => [
	{
		no: 1,
		name: "speaker_update",
		kind: "scalar",
		T: 5,
		oneof: "scenario"
	},
	{
		no: 2,
		name: "node_failure",
		kind: "scalar",
		T: 8,
		oneof: "scenario"
	},
	{
		no: 3,
		name: "migration",
		kind: "scalar",
		T: 8,
		oneof: "scenario"
	},
	{
		no: 4,
		name: "server_leave",
		kind: "scalar",
		T: 8,
		oneof: "scenario"
	},
	{
		no: 5,
		name: "switch_candidate_protocol",
		kind: "enum",
		T: proto3.getEnumType(CandidateProtocol),
		oneof: "scenario"
	},
	{
		no: 6,
		name: "subscriber_bandwidth",
		kind: "scalar",
		T: 3,
		oneof: "scenario"
	},
	{
		no: 7,
		name: "disconnect_signal_on_resume",
		kind: "scalar",
		T: 8,
		oneof: "scenario"
	},
	{
		no: 8,
		name: "disconnect_signal_on_resume_no_messages",
		kind: "scalar",
		T: 8,
		oneof: "scenario"
	},
	{
		no: 9,
		name: "leave_request_full_reconnect",
		kind: "scalar",
		T: 8,
		oneof: "scenario"
	}
]), Ping = /* @__PURE__ */ proto3.makeMessageType("livekit.Ping", () => [{
	no: 1,
	name: "timestamp",
	kind: "scalar",
	T: 3
}, {
	no: 2,
	name: "rtt",
	kind: "scalar",
	T: 3
}]), Pong = /* @__PURE__ */ proto3.makeMessageType("livekit.Pong", () => [{
	no: 1,
	name: "last_ping_timestamp",
	kind: "scalar",
	T: 3
}, {
	no: 2,
	name: "timestamp",
	kind: "scalar",
	T: 3
}]), RegionSettings = /* @__PURE__ */ proto3.makeMessageType("livekit.RegionSettings", () => [{
	no: 1,
	name: "regions",
	kind: "message",
	T: RegionInfo,
	repeated: !0
}]), RegionInfo = /* @__PURE__ */ proto3.makeMessageType("livekit.RegionInfo", () => [
	{
		no: 1,
		name: "region",
		kind: "scalar",
		T: 9
	},
	{
		no: 2,
		name: "url",
		kind: "scalar",
		T: 9
	},
	{
		no: 3,
		name: "distance",
		kind: "scalar",
		T: 3
	}
]), SubscriptionResponse = /* @__PURE__ */ proto3.makeMessageType("livekit.SubscriptionResponse", () => [{
	no: 1,
	name: "track_sid",
	kind: "scalar",
	T: 9
}, {
	no: 2,
	name: "err",
	kind: "enum",
	T: proto3.getEnumType(SubscriptionError)
}]), RequestResponse = /* @__PURE__ */ proto3.makeMessageType("livekit.RequestResponse", () => [
	{
		no: 1,
		name: "request_id",
		kind: "scalar",
		T: 13
	},
	{
		no: 2,
		name: "reason",
		kind: "enum",
		T: proto3.getEnumType(RequestResponse_Reason)
	},
	{
		no: 3,
		name: "message",
		kind: "scalar",
		T: 9
	},
	{
		no: 4,
		name: "trickle",
		kind: "message",
		T: TrickleRequest,
		oneof: "request"
	},
	{
		no: 5,
		name: "add_track",
		kind: "message",
		T: AddTrackRequest,
		oneof: "request"
	},
	{
		no: 6,
		name: "mute",
		kind: "message",
		T: MuteTrackRequest,
		oneof: "request"
	},
	{
		no: 7,
		name: "update_metadata",
		kind: "message",
		T: UpdateParticipantMetadata,
		oneof: "request"
	},
	{
		no: 8,
		name: "update_audio_track",
		kind: "message",
		T: UpdateLocalAudioTrack,
		oneof: "request"
	},
	{
		no: 9,
		name: "update_video_track",
		kind: "message",
		T: UpdateLocalVideoTrack,
		oneof: "request"
	},
	{
		no: 10,
		name: "publish_data_track",
		kind: "message",
		T: PublishDataTrackRequest,
		oneof: "request"
	},
	{
		no: 11,
		name: "unpublish_data_track",
		kind: "message",
		T: UnpublishDataTrackRequest,
		oneof: "request"
	}
]), RequestResponse_Reason = /* @__PURE__ */ proto3.makeEnum("livekit.RequestResponse.Reason", [
	{
		no: 0,
		name: "OK"
	},
	{
		no: 1,
		name: "NOT_FOUND"
	},
	{
		no: 2,
		name: "NOT_ALLOWED"
	},
	{
		no: 3,
		name: "LIMIT_EXCEEDED"
	},
	{
		no: 4,
		name: "QUEUED"
	},
	{
		no: 5,
		name: "UNSUPPORTED_TYPE"
	},
	{
		no: 6,
		name: "UNCLASSIFIED_ERROR"
	},
	{
		no: 7,
		name: "INVALID_HANDLE"
	},
	{
		no: 8,
		name: "INVALID_NAME"
	},
	{
		no: 9,
		name: "DUPLICATE_HANDLE"
	},
	{
		no: 10,
		name: "DUPLICATE_NAME"
	},
	{
		no: 11,
		name: "INVALID_REQUEST"
	}
]), TrackSubscribed = /* @__PURE__ */ proto3.makeMessageType("livekit.TrackSubscribed", () => [{
	no: 1,
	name: "track_sid",
	kind: "scalar",
	T: 9
}]), ConnectionSettings = /* @__PURE__ */ proto3.makeMessageType("livekit.ConnectionSettings", () => [
	{
		no: 1,
		name: "auto_subscribe",
		kind: "scalar",
		T: 8
	},
	{
		no: 2,
		name: "adaptive_stream",
		kind: "scalar",
		T: 8
	},
	{
		no: 3,
		name: "subscriber_allow_pause",
		kind: "scalar",
		T: 8,
		opt: !0
	},
	{
		no: 4,
		name: "disable_ice_lite",
		kind: "scalar",
		T: 8
	},
	{
		no: 5,
		name: "auto_subscribe_data_track",
		kind: "scalar",
		T: 8,
		opt: !0
	}
]), JoinRequest = /* @__PURE__ */ proto3.makeMessageType("livekit.JoinRequest", () => [
	{
		no: 1,
		name: "client_info",
		kind: "message",
		T: ClientInfo
	},
	{
		no: 2,
		name: "connection_settings",
		kind: "message",
		T: ConnectionSettings
	},
	{
		no: 3,
		name: "metadata",
		kind: "scalar",
		T: 9
	},
	{
		no: 4,
		name: "participant_attributes",
		kind: "map",
		K: 9,
		V: {
			kind: "scalar",
			T: 9
		}
	},
	{
		no: 5,
		name: "add_track_requests",
		kind: "message",
		T: AddTrackRequest,
		repeated: !0
	},
	{
		no: 6,
		name: "publisher_offer",
		kind: "message",
		T: SessionDescription
	},
	{
		no: 7,
		name: "reconnect",
		kind: "scalar",
		T: 8
	},
	{
		no: 8,
		name: "reconnect_reason",
		kind: "enum",
		T: proto3.getEnumType(ReconnectReason)
	},
	{
		no: 9,
		name: "participant_sid",
		kind: "scalar",
		T: 9
	},
	{
		no: 10,
		name: "sync_state",
		kind: "message",
		T: SyncState
	}
]), WrappedJoinRequest = /* @__PURE__ */ proto3.makeMessageType("livekit.WrappedJoinRequest", () => [{
	no: 1,
	name: "compression",
	kind: "enum",
	T: proto3.getEnumType(WrappedJoinRequest_Compression)
}, {
	no: 2,
	name: "join_request",
	kind: "scalar",
	T: 12
}]), WrappedJoinRequest_Compression = /* @__PURE__ */ proto3.makeEnum("livekit.WrappedJoinRequest.Compression", [{
	no: 0,
	name: "NONE"
}, {
	no: 1,
	name: "GZIP"
}]), MediaSectionsRequirement = /* @__PURE__ */ proto3.makeMessageType("livekit.MediaSectionsRequirement", () => [{
	no: 1,
	name: "num_audios",
	kind: "scalar",
	T: 13
}, {
	no: 2,
	name: "num_videos",
	kind: "scalar",
	T: 13
}]);
function getDefaultExportFromCjs(c) {
	return c && c.__esModule && Object.prototype.hasOwnProperty.call(c, "default") ? c.default : c;
}
var loglevel$1 = { exports: {} }, loglevel = loglevel$1.exports, hasRequiredLoglevel;
function requireLoglevel() {
	return hasRequiredLoglevel ? loglevel$1.exports : (hasRequiredLoglevel = 1, (function(c) {
		(function(F, I) {
			c.exports ? c.exports = I() : F.log = I();
		})(loglevel, function() {
			var c = function() {}, F = "undefined", I = typeof window !== F && typeof window.navigator !== F && /Trident\/|MSIE /.test(window.navigator.userAgent), L = [
				"trace",
				"debug",
				"info",
				"warn",
				"error"
			], R = {}, z = null;
			function B(c, F) {
				var I = c[F];
				if (typeof I.bind == "function") return I.bind(c);
				try {
					return Function.prototype.bind.call(I, c);
				} catch {
					return function() {
						return Function.prototype.apply.apply(I, [c, arguments]);
					};
				}
			}
			function V() {
				console.log && (console.log.apply ? console.log.apply(console, arguments) : Function.prototype.apply.apply(console.log, [console, arguments])), console.trace && console.trace();
			}
			function H(L) {
				return L === "debug" && (L = "log"), typeof console === F ? !1 : L === "trace" && I ? V : console[L] === void 0 ? console.log === void 0 ? c : B(console, "log") : B(console, L);
			}
			function U() {
				for (var I = this.getLevel(), R = 0; R < L.length; R++) {
					var z = L[R];
					this[z] = R < I ? c : this.methodFactory(z, I, this.name);
				}
				if (this.log = this.debug, typeof console === F && I < this.levels.SILENT) return "No console available for logging";
			}
			function W(c) {
				return function() {
					typeof console !== F && (U.call(this), this[c].apply(this, arguments));
				};
			}
			function G(c, F, I) {
				return H(c) || W.apply(this, arguments);
			}
			function K(c, I) {
				var B = this, V, H, W, K = "loglevel";
				typeof c == "string" ? K += ":" + c : typeof c == "symbol" && (K = void 0);
				function q(c) {
					var I = (L[c] || "silent").toUpperCase();
					if (!(typeof window === F || !K)) {
						try {
							window.localStorage[K] = I;
							return;
						} catch {}
						try {
							window.document.cookie = encodeURIComponent(K) + "=" + I + ";";
						} catch {}
					}
				}
				function J() {
					var c;
					if (!(typeof window === F || !K)) {
						try {
							c = window.localStorage[K];
						} catch {}
						if (typeof c === F) try {
							var I = window.document.cookie, L = encodeURIComponent(K), R = I.indexOf(L + "=");
							R !== -1 && (c = /^([^;]+)/.exec(I.slice(R + L.length + 1))[1]);
						} catch {}
						return B.levels[c] === void 0 && (c = void 0), c;
					}
				}
				function Y() {
					if (!(typeof window === F || !K)) {
						try {
							window.localStorage.removeItem(K);
						} catch {}
						try {
							window.document.cookie = encodeURIComponent(K) + "=; expires=Thu, 01 Jan 1970 00:00:00 UTC";
						} catch {}
					}
				}
				function X(c) {
					var F = c;
					if (typeof F == "string" && B.levels[F.toUpperCase()] !== void 0 && (F = B.levels[F.toUpperCase()]), typeof F == "number" && F >= 0 && F <= B.levels.SILENT) return F;
					throw TypeError("log.setLevel() called with invalid level: " + c);
				}
				B.name = c, B.levels = {
					TRACE: 0,
					DEBUG: 1,
					INFO: 2,
					WARN: 3,
					ERROR: 4,
					SILENT: 5
				}, B.methodFactory = I || G, B.getLevel = function() {
					return W ?? H ?? V;
				}, B.setLevel = function(c, F) {
					return W = X(c), F !== !1 && q(W), U.call(B);
				}, B.setDefaultLevel = function(c) {
					H = X(c), J() || B.setLevel(c, !1);
				}, B.resetLevel = function() {
					W = null, Y(), U.call(B);
				}, B.enableAll = function(c) {
					B.setLevel(B.levels.TRACE, c);
				}, B.disableAll = function(c) {
					B.setLevel(B.levels.SILENT, c);
				}, B.rebuild = function() {
					if (z !== B && (V = X(z.getLevel())), U.call(B), z === B) for (var c in R) R[c].rebuild();
				}, V = X(z ? z.getLevel() : "WARN");
				var Z = J();
				Z != null && (W = X(Z)), U.call(B);
			}
			z = new K(), z.getLogger = function(c) {
				if (typeof c != "symbol" && typeof c != "string" || c === "") throw TypeError("You must supply a name when creating a logger.");
				var F = R[c];
				return F ||= R[c] = new K(c, z.methodFactory), F;
			};
			var q = typeof window === F ? void 0 : window.log;
			return z.noConflict = function() {
				return typeof window !== F && window.log === z && (window.log = q), z;
			}, z.getLoggers = function() {
				return R;
			}, z.default = z, z;
		});
	})(loglevel$1), loglevel$1.exports);
}
var loglevelExports = requireLoglevel(), LogLevel;
(function(c) {
	c[c.trace = 0] = "trace", c[c.debug = 1] = "debug", c[c.info = 2] = "info", c[c.warn = 3] = "warn", c[c.error = 4] = "error", c[c.silent = 5] = "silent";
})(LogLevel ||= {});
var LoggerNames;
(function(c) {
	c.Default = "livekit", c.Room = "livekit-room", c.TokenSource = "livekit-token-source", c.Participant = "livekit-participant", c.Track = "livekit-track", c.Publication = "livekit-track-publication", c.Engine = "livekit-engine", c.Signal = "livekit-signal", c.PCManager = "livekit-pc-manager", c.PCTransport = "livekit-pc-transport", c.E2EE = "lk-e2ee", c.DataTracks = "livekit-data-tracks", c.Region = "livekit-region", c.ICE = "livekit-ice", c.Stats = "livekit-stats";
})(LoggerNames ||= {});
var livekitLogger = loglevelExports.getLogger(LoggerNames.Default);
Object.values(LoggerNames).map((c) => loglevelExports.getLogger(c)), livekitLogger.setDefaultLevel(LogLevel.info);
function getLogger(c, F) {
	let I = loglevelExports.getLogger(c);
	return I.setDefaultLevel(livekitLogger.getLevel()), F ? wrapWithContext(I, F) : I;
}
function wrapWithContext(c, F) {
	let I = (I) => (L, R) => {
		let z = F(), B = z || R ? Object.assign(Object.assign({}, z), R) : void 0;
		c[I](L, B);
	}, L = Object.create(c);
	return L.trace = I("trace"), L.debug = I("debug"), L.info = I("info"), L.warn = I("warn"), L.error = I("error"), L;
}
var workerLogger = loglevelExports.getLogger(LoggerNames.E2EE), workerLogLevelListeners = /* @__PURE__ */ new Set(), originalWorkerSetLevel = workerLogger.setLevel.bind(workerLogger);
workerLogger.setLevel = (c, F) => {
	originalWorkerSetLevel(c, F);
	let I = workerLogger.getLevel();
	workerLogLevelListeners.forEach((c) => c(I));
};
function onWorkerLogLevelChanged(c) {
	return workerLogLevelListeners.add(c), () => {
		workerLogLevelListeners.delete(c);
	};
}
var maxRetryDelay = 7e3, DEFAULT_RETRY_DELAYS_IN_MS = [
	0,
	300,
	4 * 300,
	9 * 300,
	16 * 300,
	maxRetryDelay,
	maxRetryDelay,
	maxRetryDelay,
	maxRetryDelay,
	maxRetryDelay
], DefaultReconnectPolicy = class {
	constructor(c) {
		this._retryDelays = c === void 0 ? DEFAULT_RETRY_DELAYS_IN_MS : [...c];
	}
	nextRetryDelayInMs(c) {
		if (c.retryCount >= this._retryDelays.length) return null;
		let F = this._retryDelays[c.retryCount];
		return c.retryCount <= 1 ? F : F + Math.random() * 1e3;
	}
};
function __rest(c, F) {
	var I = {};
	for (var L in c) Object.prototype.hasOwnProperty.call(c, L) && F.indexOf(L) < 0 && (I[L] = c[L]);
	if (c != null && typeof Object.getOwnPropertySymbols == "function") for (var R = 0, L = Object.getOwnPropertySymbols(c); R < L.length; R++) F.indexOf(L[R]) < 0 && Object.prototype.propertyIsEnumerable.call(c, L[R]) && (I[L[R]] = c[L[R]]);
	return I;
}
function __awaiter(c, F, I, L) {
	function R(c) {
		return c instanceof I ? c : new I(function(F) {
			F(c);
		});
	}
	return new (I ||= Promise)(function(I, z) {
		function B(c) {
			try {
				H(L.next(c));
			} catch (c) {
				z(c);
			}
		}
		function V(c) {
			try {
				H(L.throw(c));
			} catch (c) {
				z(c);
			}
		}
		function H(c) {
			c.done ? I(c.value) : R(c.value).then(B, V);
		}
		H((L = L.apply(c, F || [])).next());
	});
}
function __values(c) {
	var F = typeof Symbol == "function" && Symbol.iterator, I = F && c[F], L = 0;
	if (I) return I.call(c);
	if (c && typeof c.length == "number") return { next: function() {
		return c && L >= c.length && (c = void 0), {
			value: c && c[L++],
			done: !c
		};
	} };
	throw TypeError(F ? "Object is not iterable." : "Symbol.iterator is not defined.");
}
function __await(c) {
	return this instanceof __await ? (this.v = c, this) : new __await(c);
}
function __asyncGenerator(c, F, I) {
	if (!Symbol.asyncIterator) throw TypeError("Symbol.asyncIterator is not defined.");
	var L = I.apply(c, F || []), R, z = [];
	return R = Object.create((typeof AsyncIterator == "function" ? AsyncIterator : Object).prototype), V("next"), V("throw"), V("return", B), R[Symbol.asyncIterator] = function() {
		return this;
	}, R;
	function B(c) {
		return function(F) {
			return Promise.resolve(F).then(c, G);
		};
	}
	function V(c, F) {
		L[c] && (R[c] = function(F) {
			return new Promise(function(I, L) {
				z.push([
					c,
					F,
					I,
					L
				]) > 1 || H(c, F);
			});
		}, F && (R[c] = F(R[c])));
	}
	function H(c, F) {
		try {
			U(L[c](F));
		} catch (c) {
			K(z[0][3], c);
		}
	}
	function U(c) {
		c.value instanceof __await ? Promise.resolve(c.value.v).then(W, G) : K(z[0][2], c);
	}
	function W(c) {
		H("next", c);
	}
	function G(c) {
		H("throw", c);
	}
	function K(c, F) {
		c(F), z.shift(), z.length && H(z[0][0], z[0][1]);
	}
}
function __asyncDelegator(c) {
	var F, I;
	return F = {}, L("next"), L("throw", function(c) {
		throw c;
	}), L("return"), F[Symbol.iterator] = function() {
		return this;
	}, F;
	function L(L, R) {
		F[L] = c[L] ? function(F) {
			return (I = !I) ? {
				value: __await(c[L](F)),
				done: !1
			} : R ? R(F) : F;
		} : R;
	}
}
function __asyncValues(c) {
	if (!Symbol.asyncIterator) throw TypeError("Symbol.asyncIterator is not defined.");
	var F = c[Symbol.asyncIterator], I;
	return F ? F.call(c) : (c = typeof __values == "function" ? __values(c) : c[Symbol.iterator](), I = {}, L("next"), L("throw"), L("return"), I[Symbol.asyncIterator] = function() {
		return this;
	}, I);
	function L(F) {
		I[F] = c[F] && function(I) {
			return new Promise(function(L, z) {
				I = c[F](I), R(L, z, I.done, I.value);
			});
		};
	}
	function R(c, F, I, L) {
		Promise.resolve(L).then(function(F) {
			c({
				value: F,
				done: I
			});
		}, F);
	}
}
var events = { exports: {} }, hasRequiredEvents;
function requireEvents() {
	if (hasRequiredEvents) return events.exports;
	hasRequiredEvents = 1;
	var c = typeof Reflect == "object" ? Reflect : null, F = c && typeof c.apply == "function" ? c.apply : function(c, F, I) {
		return Function.prototype.apply.call(c, F, I);
	}, I = c && typeof c.ownKeys == "function" ? c.ownKeys : Object.getOwnPropertySymbols ? function(c) {
		return Object.getOwnPropertyNames(c).concat(Object.getOwnPropertySymbols(c));
	} : function(c) {
		return Object.getOwnPropertyNames(c);
	};
	function L(c) {
		console && console.warn && console.warn(c);
	}
	var R = Number.isNaN || function(c) {
		return c !== c;
	};
	function z() {
		z.init.call(this);
	}
	events.exports = z, events.exports.once = Z, z.EventEmitter = z, z.prototype._events = void 0, z.prototype._eventsCount = 0, z.prototype._maxListeners = void 0;
	var B = 10;
	function V(c) {
		if (typeof c != "function") throw TypeError("The \"listener\" argument must be of type Function. Received type " + typeof c);
	}
	Object.defineProperty(z, "defaultMaxListeners", {
		enumerable: !0,
		get: function() {
			return B;
		},
		set: function(c) {
			if (typeof c != "number" || c < 0 || R(c)) throw RangeError("The value of \"defaultMaxListeners\" is out of range. It must be a non-negative number. Received " + c + ".");
			B = c;
		}
	}), z.init = function() {
		(this._events === void 0 || this._events === Object.getPrototypeOf(this)._events) && (this._events = Object.create(null), this._eventsCount = 0), this._maxListeners = this._maxListeners || void 0;
	}, z.prototype.setMaxListeners = function(c) {
		if (typeof c != "number" || c < 0 || R(c)) throw RangeError("The value of \"n\" is out of range. It must be a non-negative number. Received " + c + ".");
		return this._maxListeners = c, this;
	};
	function H(c) {
		return c._maxListeners === void 0 ? z.defaultMaxListeners : c._maxListeners;
	}
	z.prototype.getMaxListeners = function() {
		return H(this);
	}, z.prototype.emit = function(c) {
		for (var I = [], L = 1; L < arguments.length; L++) I.push(arguments[L]);
		var R = c === "error", z = this._events;
		if (z !== void 0) R &&= z.error === void 0;
		else if (!R) return !1;
		if (R) {
			var B;
			if (I.length > 0 && (B = I[0]), B instanceof Error) throw B;
			var V = /* @__PURE__ */ Error("Unhandled error." + (B ? " (" + B.message + ")" : ""));
			throw V.context = B, V;
		}
		var H = z[c];
		if (H === void 0) return !1;
		if (typeof H == "function") F(H, this, I);
		else for (var U = H.length, W = J(H, U), L = 0; L < U; ++L) F(W[L], this, I);
		return !0;
	};
	function U(c, F, I, R) {
		var z, B, U;
		if (V(I), B = c._events, B === void 0 ? (B = c._events = Object.create(null), c._eventsCount = 0) : (B.newListener !== void 0 && (c.emit("newListener", F, I.listener ? I.listener : I), B = c._events), U = B[F]), U === void 0) U = B[F] = I, ++c._eventsCount;
		else if (typeof U == "function" ? U = B[F] = R ? [I, U] : [U, I] : R ? U.unshift(I) : U.push(I), z = H(c), z > 0 && U.length > z && !U.warned) {
			U.warned = !0;
			var W = /* @__PURE__ */ Error("Possible EventEmitter memory leak detected. " + U.length + " " + String(F) + " listeners added. Use emitter.setMaxListeners() to increase limit");
			W.name = "MaxListenersExceededWarning", W.emitter = c, W.type = F, W.count = U.length, L(W);
		}
		return c;
	}
	z.prototype.addListener = function(c, F) {
		return U(this, c, F, !1);
	}, z.prototype.on = z.prototype.addListener, z.prototype.prependListener = function(c, F) {
		return U(this, c, F, !0);
	};
	function W() {
		if (!this.fired) return this.target.removeListener(this.type, this.wrapFn), this.fired = !0, arguments.length === 0 ? this.listener.call(this.target) : this.listener.apply(this.target, arguments);
	}
	function G(c, F, I) {
		var L = {
			fired: !1,
			wrapFn: void 0,
			target: c,
			type: F,
			listener: I
		}, R = W.bind(L);
		return R.listener = I, L.wrapFn = R, R;
	}
	z.prototype.once = function(c, F) {
		return V(F), this.on(c, G(this, c, F)), this;
	}, z.prototype.prependOnceListener = function(c, F) {
		return V(F), this.prependListener(c, G(this, c, F)), this;
	}, z.prototype.removeListener = function(c, F) {
		var I, L, R, z, B;
		if (V(F), L = this._events, L === void 0 || (I = L[c], I === void 0)) return this;
		if (I === F || I.listener === F) --this._eventsCount === 0 ? this._events = Object.create(null) : (delete L[c], L.removeListener && this.emit("removeListener", c, I.listener || F));
		else if (typeof I != "function") {
			for (R = -1, z = I.length - 1; z >= 0; z--) if (I[z] === F || I[z].listener === F) {
				B = I[z].listener, R = z;
				break;
			}
			if (R < 0) return this;
			R === 0 ? I.shift() : Y(I, R), I.length === 1 && (L[c] = I[0]), L.removeListener !== void 0 && this.emit("removeListener", c, B || F);
		}
		return this;
	}, z.prototype.off = z.prototype.removeListener, z.prototype.removeAllListeners = function(c) {
		var F, I = this._events, L;
		if (I === void 0) return this;
		if (I.removeListener === void 0) return arguments.length === 0 ? (this._events = Object.create(null), this._eventsCount = 0) : I[c] !== void 0 && (--this._eventsCount === 0 ? this._events = Object.create(null) : delete I[c]), this;
		if (arguments.length === 0) {
			var R = Object.keys(I), z;
			for (L = 0; L < R.length; ++L) z = R[L], z !== "removeListener" && this.removeAllListeners(z);
			return this.removeAllListeners("removeListener"), this._events = Object.create(null), this._eventsCount = 0, this;
		}
		if (F = I[c], typeof F == "function") this.removeListener(c, F);
		else if (F !== void 0) for (L = F.length - 1; L >= 0; L--) this.removeListener(c, F[L]);
		return this;
	};
	function K(c, F, I) {
		var L = c._events;
		if (L === void 0) return [];
		var R = L[F];
		return R === void 0 ? [] : typeof R == "function" ? I ? [R.listener || R] : [R] : I ? X(R) : J(R, R.length);
	}
	z.prototype.listeners = function(c) {
		return K(this, c, !0);
	}, z.prototype.rawListeners = function(c) {
		return K(this, c, !1);
	}, z.listenerCount = function(c, F) {
		return typeof c.listenerCount == "function" ? c.listenerCount(F) : q.call(c, F);
	}, z.prototype.listenerCount = q;
	function q(c) {
		var F = this._events;
		if (F !== void 0) {
			var I = F[c];
			if (typeof I == "function") return 1;
			if (I !== void 0) return I.length;
		}
		return 0;
	}
	z.prototype.eventNames = function() {
		return this._eventsCount > 0 ? I(this._events) : [];
	};
	function J(c, F) {
		for (var I = Array(F), L = 0; L < F; ++L) I[L] = c[L];
		return I;
	}
	function Y(c, F) {
		for (; F + 1 < c.length; F++) c[F] = c[F + 1];
		c.pop();
	}
	function X(c) {
		for (var F = Array(c.length), I = 0; I < F.length; ++I) F[I] = c[I].listener || c[I];
		return F;
	}
	function Z(c, F) {
		return new Promise(function(I, L) {
			function R(I) {
				c.removeListener(F, z), L(I);
			}
			function z() {
				typeof c.removeListener == "function" && c.removeListener("error", R), I([].slice.call(arguments));
			}
			$(c, F, z, { once: !0 }), F !== "error" && Q(c, R, { once: !0 });
		});
	}
	function Q(c, F, I) {
		typeof c.on == "function" && $(c, "error", F, I);
	}
	function $(c, F, I, L) {
		if (typeof c.on == "function") L.once ? c.once(F, I) : c.on(F, I);
		else if (typeof c.addEventListener == "function") c.addEventListener(F, function R(z) {
			L.once && c.removeEventListener(F, R), I(z);
		});
		else throw TypeError("The \"emitter\" argument must be of type EventEmitter. Received type " + typeof c);
	}
	return events.exports;
}
var eventsExports = requireEvents(), logDisabled_ = !0, deprecationWarnings_ = !0;
function extractVersion(c, F, I) {
	let L = c.match(F);
	return L && L.length >= I && parseFloat(L[I], 10);
}
function wrapPeerConnectionEvent(c, F, I) {
	if (!c.RTCPeerConnection) return;
	if (!Object.getOwnPropertyDescriptor(EventTarget.prototype, "addEventListener").writable) {
		log$5("Unable to polyfill events");
		return;
	}
	let L = c.RTCPeerConnection.prototype, R = L.addEventListener;
	L.addEventListener = function(c, L) {
		if (c !== F) return R.apply(this, arguments);
		let z = (c) => {
			let F = I(c);
			F && (L.handleEvent ? L.handleEvent(F) : L(F));
		};
		return this._eventMap = this._eventMap || {}, this._eventMap[F] || (this._eventMap[F] = /* @__PURE__ */ new Map()), this._eventMap[F].set(L, z), R.apply(this, [c, z]);
	};
	let z = L.removeEventListener;
	L.removeEventListener = function(c, I) {
		if (c !== F || !this._eventMap || !this._eventMap[F] || !this._eventMap[F].has(I)) return z.apply(this, arguments);
		let L = this._eventMap[F].get(I);
		return this._eventMap[F].delete(I), this._eventMap[F].size === 0 && delete this._eventMap[F], Object.keys(this._eventMap).length === 0 && delete this._eventMap, z.apply(this, [c, L]);
	}, Object.defineProperty(L, "on" + F, {
		get() {
			return this["_on" + F];
		},
		set(c) {
			this["_on" + F] && (this.removeEventListener(F, this["_on" + F]), delete this["_on" + F]), c && this.addEventListener(F, this["_on" + F] = c);
		},
		enumerable: !0,
		configurable: !0
	});
}
function disableLog(c) {
	return typeof c == "boolean" ? (logDisabled_ = c, c ? "adapter.js logging disabled" : "adapter.js logging enabled") : /* @__PURE__ */ Error("Argument type: " + typeof c + ". Please use a boolean.");
}
function disableWarnings(c) {
	return typeof c == "boolean" ? (deprecationWarnings_ = !c, "adapter.js deprecation warnings " + (c ? "disabled" : "enabled")) : /* @__PURE__ */ Error("Argument type: " + typeof c + ". Please use a boolean.");
}
function log$5() {
	if (typeof window == "object") {
		if (logDisabled_) return;
		typeof console < "u" && typeof console.log == "function" && console.log.apply(console, arguments);
	}
}
function deprecated(c, F) {
	deprecationWarnings_ && console.warn(c + " is deprecated, please use " + F + " instead.");
}
function detectBrowser(c) {
	let F = {
		browser: null,
		version: null
	};
	if (c === void 0 || !c.navigator || !c.navigator.userAgent) return F.browser = "Not a browser.", F;
	let I = c.navigator;
	if (I.userAgentData && I.userAgentData.brands) {
		let c = I.userAgentData.brands.find((c) => c.brand === "Chromium");
		if (c) {
			let F = parseInt(c.version, 10);
			if (F >= 90) return {
				browser: "chrome",
				version: F
			};
		}
	}
	if (I.mozGetUserMedia) F.browser = "firefox", F.version = parseInt(extractVersion(I.userAgent, /Firefox\/(\d+)\./, 1));
	else if (I.webkitGetUserMedia || c.isSecureContext === !1 && c.webkitRTCPeerConnection) F.browser = "chrome", F.version = parseInt(extractVersion(I.userAgent, /Chrom(e|ium)\/(\d+)\./, 2)) || null;
	else if (c.RTCPeerConnection && I.userAgent.match(/AppleWebKit\/(\d+)\./)) F.browser = "safari", F.version = parseInt(extractVersion(I.userAgent, /AppleWebKit\/(\d+)\./, 1)), F.supportsUnifiedPlan = c.RTCRtpTransceiver && "currentDirection" in c.RTCRtpTransceiver.prototype, F._safariVersion = extractVersion(I.userAgent, /Version\/(\d+(\.?\d+))/, 1);
	else return F.browser = "Not a supported browser.", F;
	return F;
}
function isObject$1(c) {
	return Object.prototype.toString.call(c) === "[object Object]";
}
function compactObject(c) {
	return isObject$1(c) ? Object.keys(c).reduce(function(F, I) {
		let L = isObject$1(c[I]), R = L ? compactObject(c[I]) : c[I], z = L && !Object.keys(R).length;
		return R === void 0 || z ? F : Object.assign(F, { [I]: R });
	}, {}) : c;
}
function walkStats(c, F, I) {
	!F || I.has(F.id) || (I.set(F.id, F), Object.keys(F).forEach((L) => {
		L.endsWith("Id") ? walkStats(c, c.get(F[L]), I) : L.endsWith("Ids") && F[L].forEach((F) => {
			walkStats(c, c.get(F), I);
		});
	}));
}
function filterStats(c, F, I) {
	let L = I ? "outbound-rtp" : "inbound-rtp", R = /* @__PURE__ */ new Map();
	if (F === null) return R;
	let z = [];
	return c.forEach((c) => {
		c.type === "track" && c.trackIdentifier === F.id && z.push(c);
	}), z.forEach((F) => {
		c.forEach((I) => {
			I.type === L && I.trackId === F.id && walkStats(c, I, R);
		});
	}), R;
}
var logging = log$5;
function shimGetUserMedia$2(c, F) {
	if (F.version >= 64) return;
	let I = c && c.navigator;
	if (!I.mediaDevices) return;
	let L = function(c) {
		if (typeof c != "object" || c.mandatory || c.optional) return c;
		let F = {};
		return Object.keys(c).forEach((I) => {
			if (I === "require" || I === "advanced" || I === "mediaSource") return;
			let L = typeof c[I] == "object" ? c[I] : { ideal: c[I] };
			L.exact !== void 0 && typeof L.exact == "number" && (L.min = L.max = L.exact);
			let R = function(c, F) {
				return c ? c + F.charAt(0).toUpperCase() + F.slice(1) : F === "deviceId" ? "sourceId" : F;
			};
			if (L.ideal !== void 0) {
				F.optional = F.optional || [];
				let c = {};
				typeof L.ideal == "number" ? (c[R("min", I)] = L.ideal, F.optional.push(c), c = {}, c[R("max", I)] = L.ideal, F.optional.push(c)) : (c[R("", I)] = L.ideal, F.optional.push(c));
			}
			L.exact !== void 0 && typeof L.exact != "number" ? (F.mandatory = F.mandatory || {}, F.mandatory[R("", I)] = L.exact) : ["min", "max"].forEach((c) => {
				L[c] !== void 0 && (F.mandatory = F.mandatory || {}, F.mandatory[R(c, I)] = L[c]);
			});
		}), c.advanced && (F.optional = (F.optional || []).concat(c.advanced)), F;
	}, R = function(c, R) {
		if (F.version >= 61) return R(c);
		if (c = JSON.parse(JSON.stringify(c)), c && typeof c.audio == "object") {
			let F = function(c, F, I) {
				F in c && !(I in c) && (c[I] = c[F], delete c[F]);
			};
			c = JSON.parse(JSON.stringify(c)), F(c.audio, "autoGainControl", "googAutoGainControl"), F(c.audio, "noiseSuppression", "googNoiseSuppression"), c.audio = L(c.audio);
		}
		if (c && typeof c.video == "object") {
			let z = c.video.facingMode;
			z &&= typeof z == "object" ? z : { ideal: z };
			let B = F.version < 66;
			if (z && (z.exact === "user" || z.exact === "environment" || z.ideal === "user" || z.ideal === "environment") && !(I.mediaDevices.getSupportedConstraints && I.mediaDevices.getSupportedConstraints().facingMode && !B)) {
				delete c.video.facingMode;
				let F;
				if (z.exact === "environment" || z.ideal === "environment" ? F = ["back", "rear"] : (z.exact === "user" || z.ideal === "user") && (F = ["front"]), F) return I.mediaDevices.enumerateDevices().then((I) => {
					I = I.filter((c) => c.kind === "videoinput");
					let B = I.find((c) => F.some((F) => c.label.toLowerCase().includes(F)));
					return !B && I.length && F.includes("back") && (B = I[I.length - 1]), B && (c.video.deviceId = z.exact ? { exact: B.deviceId } : { ideal: B.deviceId }), c.video = L(c.video), logging("chrome: " + JSON.stringify(c)), R(c);
				});
			}
			c.video = L(c.video);
		}
		return logging("chrome: " + JSON.stringify(c)), R(c);
	}, z = function(c) {
		return F.version >= 64 ? c : {
			name: {
				PermissionDeniedError: "NotAllowedError",
				PermissionDismissedError: "NotAllowedError",
				InvalidStateError: "NotAllowedError",
				DevicesNotFoundError: "NotFoundError",
				ConstraintNotSatisfiedError: "OverconstrainedError",
				TrackStartError: "NotReadableError",
				MediaDeviceFailedDueToShutdown: "NotAllowedError",
				MediaDeviceKillSwitchOn: "NotAllowedError",
				TabCaptureError: "AbortError",
				ScreenCaptureError: "AbortError",
				DeviceCaptureError: "AbortError"
			}[c.name] || c.name,
			message: c.message,
			constraint: c.constraint || c.constraintName,
			toString() {
				return this.name + (this.message && ": ") + this.message;
			}
		};
	};
	if (I.getUserMedia = function(c, F, L) {
		R(c, (c) => {
			I.webkitGetUserMedia(c, F, (c) => {
				L && L(z(c));
			});
		});
	}.bind(I), I.mediaDevices.getUserMedia) {
		let c = I.mediaDevices.getUserMedia.bind(I.mediaDevices);
		I.mediaDevices.getUserMedia = function(F) {
			return R(F, (F) => c(F).then((c) => {
				if (F.audio && !c.getAudioTracks().length || F.video && !c.getVideoTracks().length) throw c.getTracks().forEach((c) => {
					c.stop();
				}), new DOMException("", "NotFoundError");
				return c;
			}, (c) => Promise.reject(z(c))));
		};
	}
}
function shimMediaStream(c) {
	c.MediaStream = c.MediaStream || c.webkitMediaStream;
}
function shimOnTrack$1(c, F) {
	if (!(F.version > 102)) if (typeof c == "object" && c.RTCPeerConnection && !("ontrack" in c.RTCPeerConnection.prototype)) {
		Object.defineProperty(c.RTCPeerConnection.prototype, "ontrack", {
			get() {
				return this._ontrack;
			},
			set(c) {
				this._ontrack && this.removeEventListener("track", this._ontrack), this.addEventListener("track", this._ontrack = c);
			},
			enumerable: !0,
			configurable: !0
		});
		let F = c.RTCPeerConnection.prototype.setRemoteDescription;
		c.RTCPeerConnection.prototype.setRemoteDescription = function() {
			return this._ontrackpoly || (this._ontrackpoly = (F) => {
				F.stream.addEventListener("addtrack", (I) => {
					let L;
					L = c.RTCPeerConnection.prototype.getReceivers ? this.getReceivers().find((c) => c.track && c.track.id === I.track.id) : { track: I.track };
					let R = new Event("track");
					R.track = I.track, R.receiver = L, R.transceiver = { receiver: L }, R.streams = [F.stream], this.dispatchEvent(R);
				}), F.stream.getTracks().forEach((I) => {
					let L;
					L = c.RTCPeerConnection.prototype.getReceivers ? this.getReceivers().find((c) => c.track && c.track.id === I.id) : { track: I };
					let R = new Event("track");
					R.track = I, R.receiver = L, R.transceiver = { receiver: L }, R.streams = [F.stream], this.dispatchEvent(R);
				});
			}, this.addEventListener("addstream", this._ontrackpoly)), F.apply(this, arguments);
		};
	} else wrapPeerConnectionEvent(c, "track", (c) => (c.transceiver || Object.defineProperty(c, "transceiver", { value: { receiver: c.receiver } }), c));
}
function shimGetSendersWithDtmf(c) {
	if (typeof c == "object" && c.RTCPeerConnection && !("getSenders" in c.RTCPeerConnection.prototype) && "createDTMFSender" in c.RTCPeerConnection.prototype) {
		let F = function(c, F) {
			return {
				track: F,
				get dtmf() {
					return this._dtmf === void 0 && (F.kind === "audio" ? this._dtmf = c.createDTMFSender(F) : this._dtmf = null), this._dtmf;
				},
				_pc: c
			};
		};
		if (!c.RTCPeerConnection.prototype.getSenders) {
			c.RTCPeerConnection.prototype.getSenders = function() {
				return this._senders = this._senders || [], this._senders.slice();
			};
			let I = c.RTCPeerConnection.prototype.addTrack;
			c.RTCPeerConnection.prototype.addTrack = function(c, L) {
				let R = I.apply(this, arguments);
				return R || (R = F(this, c), this._senders.push(R)), R;
			};
			let L = c.RTCPeerConnection.prototype.removeTrack;
			c.RTCPeerConnection.prototype.removeTrack = function(c) {
				L.apply(this, arguments);
				let F = this._senders.indexOf(c);
				F !== -1 && this._senders.splice(F, 1);
			};
		}
		let I = c.RTCPeerConnection.prototype.addStream;
		c.RTCPeerConnection.prototype.addStream = function(c) {
			this._senders = this._senders || [], I.apply(this, [c]), c.getTracks().forEach((c) => {
				this._senders.push(F(this, c));
			});
		};
		let L = c.RTCPeerConnection.prototype.removeStream;
		c.RTCPeerConnection.prototype.removeStream = function(c) {
			this._senders = this._senders || [], L.apply(this, [c]), c.getTracks().forEach((c) => {
				let F = this._senders.find((F) => F.track === c);
				F && this._senders.splice(this._senders.indexOf(F), 1);
			});
		};
	} else if (typeof c == "object" && c.RTCPeerConnection && "getSenders" in c.RTCPeerConnection.prototype && "createDTMFSender" in c.RTCPeerConnection.prototype && c.RTCRtpSender && !("dtmf" in c.RTCRtpSender.prototype)) {
		let F = c.RTCPeerConnection.prototype.getSenders;
		c.RTCPeerConnection.prototype.getSenders = function() {
			let c = F.apply(this, []);
			return c.forEach((c) => c._pc = this), c;
		}, Object.defineProperty(c.RTCRtpSender.prototype, "dtmf", { get() {
			return this._dtmf === void 0 && (this.track.kind === "audio" ? this._dtmf = this._pc.createDTMFSender(this.track) : this._dtmf = null), this._dtmf;
		} });
	}
}
function shimSenderReceiverGetStats(c, F) {
	if (F.version >= 67 || !(typeof c == "object" && c.RTCPeerConnection && c.RTCRtpSender && c.RTCRtpReceiver)) return;
	if (!("getStats" in c.RTCRtpSender.prototype)) {
		let F = c.RTCPeerConnection.prototype.getSenders;
		F && (c.RTCPeerConnection.prototype.getSenders = function() {
			let c = F.apply(this, []);
			return c.forEach((c) => c._pc = this), c;
		});
		let I = c.RTCPeerConnection.prototype.addTrack;
		I && (c.RTCPeerConnection.prototype.addTrack = function() {
			let c = I.apply(this, arguments);
			return c._pc = this, c;
		}), c.RTCRtpSender.prototype.getStats = function() {
			let c = this;
			return this._pc.getStats().then((F) => filterStats(F, c.track, !0));
		};
	}
	if (!("getStats" in c.RTCRtpReceiver.prototype)) {
		let F = c.RTCPeerConnection.prototype.getReceivers;
		F && (c.RTCPeerConnection.prototype.getReceivers = function() {
			let c = F.apply(this, []);
			return c.forEach((c) => c._pc = this), c;
		}), wrapPeerConnectionEvent(c, "track", (c) => (c.receiver._pc = c.srcElement, c)), c.RTCRtpReceiver.prototype.getStats = function() {
			let c = this;
			return this._pc.getStats().then((F) => filterStats(F, c.track, !1));
		};
	}
	if (!("getStats" in c.RTCRtpSender.prototype && "getStats" in c.RTCRtpReceiver.prototype)) return;
	let I = c.RTCPeerConnection.prototype.getStats;
	c.RTCPeerConnection.prototype.getStats = function() {
		if (arguments.length > 0 && arguments[0] instanceof c.MediaStreamTrack) {
			let c = arguments[0], F, I, L;
			return this.getSenders().forEach((I) => {
				I.track === c && (F ? L = !0 : F = I);
			}), this.getReceivers().forEach((F) => (F.track === c && (I ? L = !0 : I = F), F.track === c)), L || F && I ? Promise.reject(new DOMException("There are more than one sender or receiver for the track.", "InvalidAccessError")) : F ? F.getStats() : I ? I.getStats() : Promise.reject(new DOMException("There is no sender or receiver for the track.", "InvalidAccessError"));
		}
		return I.apply(this, arguments);
	};
}
function shimAddTrackRemoveTrackWithNative(c) {
	c.RTCPeerConnection.prototype.getLocalStreams = function() {
		return this._shimmedLocalStreams = this._shimmedLocalStreams || {}, Object.keys(this._shimmedLocalStreams).map((c) => this._shimmedLocalStreams[c][0]);
	};
	let F = c.RTCPeerConnection.prototype.addTrack;
	c.RTCPeerConnection.prototype.addTrack = function(c, I) {
		if (!I) return F.apply(this, arguments);
		this._shimmedLocalStreams = this._shimmedLocalStreams || {};
		let L = F.apply(this, arguments);
		return this._shimmedLocalStreams[I.id] ? this._shimmedLocalStreams[I.id].indexOf(L) === -1 && this._shimmedLocalStreams[I.id].push(L) : this._shimmedLocalStreams[I.id] = [I, L], L;
	};
	let I = c.RTCPeerConnection.prototype.addStream;
	c.RTCPeerConnection.prototype.addStream = function(c) {
		this._shimmedLocalStreams = this._shimmedLocalStreams || {}, c.getTracks().forEach((c) => {
			if (this.getSenders().find((F) => F.track === c)) throw new DOMException("Track already exists.", "InvalidAccessError");
		});
		let F = this.getSenders();
		I.apply(this, arguments);
		let L = this.getSenders().filter((c) => F.indexOf(c) === -1);
		this._shimmedLocalStreams[c.id] = [c].concat(L);
	};
	let L = c.RTCPeerConnection.prototype.removeStream;
	c.RTCPeerConnection.prototype.removeStream = function(c) {
		return this._shimmedLocalStreams = this._shimmedLocalStreams || {}, delete this._shimmedLocalStreams[c.id], L.apply(this, arguments);
	};
	let R = c.RTCPeerConnection.prototype.removeTrack;
	c.RTCPeerConnection.prototype.removeTrack = function(c) {
		return this._shimmedLocalStreams = this._shimmedLocalStreams || {}, c && Object.keys(this._shimmedLocalStreams).forEach((F) => {
			let I = this._shimmedLocalStreams[F].indexOf(c);
			I !== -1 && this._shimmedLocalStreams[F].splice(I, 1), this._shimmedLocalStreams[F].length === 1 && delete this._shimmedLocalStreams[F];
		}), R.apply(this, arguments);
	};
}
function shimAddTrackRemoveTrack(c, F) {
	if (!c.RTCPeerConnection) return;
	if (c.RTCPeerConnection.prototype.addTrack && F.version >= 65) return shimAddTrackRemoveTrackWithNative(c);
	let I = c.RTCPeerConnection.prototype.getLocalStreams;
	c.RTCPeerConnection.prototype.getLocalStreams = function() {
		let c = I.apply(this);
		return this._reverseStreams = this._reverseStreams || {}, c.map((c) => this._reverseStreams[c.id]);
	};
	let L = c.RTCPeerConnection.prototype.addStream;
	c.RTCPeerConnection.prototype.addStream = function(F) {
		if (this._streams = this._streams || {}, this._reverseStreams = this._reverseStreams || {}, F.getTracks().forEach((c) => {
			if (this.getSenders().find((F) => F.track === c)) throw new DOMException("Track already exists.", "InvalidAccessError");
		}), !this._reverseStreams[F.id]) {
			let I = new c.MediaStream(F.getTracks());
			this._streams[F.id] = I, this._reverseStreams[I.id] = F, F = I;
		}
		L.apply(this, [F]);
	};
	let R = c.RTCPeerConnection.prototype.removeStream;
	c.RTCPeerConnection.prototype.removeStream = function(c) {
		this._streams = this._streams || {}, this._reverseStreams = this._reverseStreams || {}, R.apply(this, [this._streams[c.id] || c]), delete this._reverseStreams[this._streams[c.id] ? this._streams[c.id].id : c.id], delete this._streams[c.id];
	}, c.RTCPeerConnection.prototype.addTrack = function(F, I) {
		if (this.signalingState === "closed") throw new DOMException("The RTCPeerConnection's signalingState is 'closed'.", "InvalidStateError");
		let L = [].slice.call(arguments, 1);
		if (L.length !== 1 || !L[0].getTracks().find((c) => c === F)) throw new DOMException("The adapter.js addTrack polyfill only supports a single  stream which is associated with the specified track.", "NotSupportedError");
		if (this.getSenders().find((c) => c.track === F)) throw new DOMException("Track already exists.", "InvalidAccessError");
		this._streams = this._streams || {}, this._reverseStreams = this._reverseStreams || {};
		let R = this._streams[I.id];
		if (R) R.addTrack(F), Promise.resolve().then(() => {
			this.dispatchEvent(new Event("negotiationneeded"));
		});
		else {
			let L = new c.MediaStream([F]);
			this._streams[I.id] = L, this._reverseStreams[L.id] = I, this.addStream(L);
		}
		return this.getSenders().find((c) => c.track === F);
	};
	function z(c, F) {
		let I = F.sdp;
		return Object.keys(c._reverseStreams || []).forEach((F) => {
			let L = c._reverseStreams[F], R = c._streams[L.id];
			I = I.replace(new RegExp(R.id, "g"), L.id);
		}), new RTCSessionDescription({
			type: F.type,
			sdp: I
		});
	}
	function B(c, F) {
		let I = F.sdp;
		return Object.keys(c._reverseStreams || []).forEach((F) => {
			let L = c._reverseStreams[F], R = c._streams[L.id];
			I = I.replace(new RegExp(L.id, "g"), R.id);
		}), new RTCSessionDescription({
			type: F.type,
			sdp: I
		});
	}
	["createOffer", "createAnswer"].forEach(function(F) {
		let I = c.RTCPeerConnection.prototype[F], L = { [F]() {
			let c = arguments;
			return arguments.length && typeof arguments[0] == "function" ? I.apply(this, [
				(F) => {
					let I = z(this, F);
					c[0].apply(null, [I]);
				},
				(F) => {
					c[1] && c[1].apply(null, F);
				},
				arguments[2]
			]) : I.apply(this, arguments).then((c) => z(this, c));
		} };
		c.RTCPeerConnection.prototype[F] = L[F];
	});
	let V = c.RTCPeerConnection.prototype.setLocalDescription;
	c.RTCPeerConnection.prototype.setLocalDescription = function() {
		return !arguments.length || !arguments[0].type || (arguments[0] = B(this, arguments[0])), V.apply(this, arguments);
	};
	let H = Object.getOwnPropertyDescriptor(c.RTCPeerConnection.prototype, "localDescription");
	Object.defineProperty(c.RTCPeerConnection.prototype, "localDescription", { get() {
		let c = H.get.apply(this);
		return c.type === "" ? c : z(this, c);
	} }), c.RTCPeerConnection.prototype.removeTrack = function(c) {
		if (this.signalingState === "closed") throw new DOMException("The RTCPeerConnection's signalingState is 'closed'.", "InvalidStateError");
		if (!c._pc) throw new DOMException("Argument 1 of RTCPeerConnection.removeTrack does not implement interface RTCRtpSender.", "TypeError");
		if (c._pc !== this) throw new DOMException("Sender was not created by this connection.", "InvalidAccessError");
		this._streams = this._streams || {};
		let F;
		Object.keys(this._streams).forEach((I) => {
			this._streams[I].getTracks().find((F) => c.track === F) && (F = this._streams[I]);
		}), F && (F.getTracks().length === 1 ? this.removeStream(this._reverseStreams[F.id]) : F.removeTrack(c.track), this.dispatchEvent(new Event("negotiationneeded")));
	};
}
function shimPeerConnection$1(c, F) {
	!c.RTCPeerConnection && c.webkitRTCPeerConnection && (c.RTCPeerConnection = c.webkitRTCPeerConnection), c.RTCPeerConnection && F.version < 53 && [
		"setLocalDescription",
		"setRemoteDescription",
		"addIceCandidate"
	].forEach(function(F) {
		let I = c.RTCPeerConnection.prototype[F], L = { [F]() {
			return arguments[0] = new (F === "addIceCandidate" ? c.RTCIceCandidate : c.RTCSessionDescription)(arguments[0]), I.apply(this, arguments);
		} };
		c.RTCPeerConnection.prototype[F] = L[F];
	});
}
function fixNegotiationNeeded(c, F) {
	F.version > 102 || wrapPeerConnectionEvent(c, "negotiationneeded", (c) => {
		let I = c.target;
		if (!((F.version < 72 || I.getConfiguration && I.getConfiguration().sdpSemantics === "plan-b") && I.signalingState !== "stable")) return c;
	});
}
var chromeShim = /* @__PURE__ */ Object.freeze({
	__proto__: null,
	fixNegotiationNeeded,
	shimAddTrackRemoveTrack,
	shimAddTrackRemoveTrackWithNative,
	shimGetSendersWithDtmf,
	shimGetUserMedia: shimGetUserMedia$2,
	shimMediaStream,
	shimOnTrack: shimOnTrack$1,
	shimPeerConnection: shimPeerConnection$1,
	shimSenderReceiverGetStats
});
function shimGetUserMedia$1(c, F) {
	let I = c && c.navigator;
	if (!I.mediaDevices) return;
	let L = c && c.MediaStreamTrack;
	if (I.getUserMedia = function(c, F, L) {
		deprecated("navigator.getUserMedia", "navigator.mediaDevices.getUserMedia"), I.mediaDevices.getUserMedia(c).then(F, L);
	}, !(F.version > 55 && "autoGainControl" in I.mediaDevices.getSupportedConstraints())) {
		let c = function(c, F, I) {
			F in c && !(I in c) && (c[I] = c[F], delete c[F]);
		}, F = I.mediaDevices.getUserMedia.bind(I.mediaDevices);
		if (I.mediaDevices.getUserMedia = function(I) {
			return typeof I == "object" && typeof I.audio == "object" && (I = JSON.parse(JSON.stringify(I)), c(I.audio, "autoGainControl", "mozAutoGainControl"), c(I.audio, "noiseSuppression", "mozNoiseSuppression")), F(I);
		}, L && L.prototype.getSettings) {
			let F = L.prototype.getSettings;
			L.prototype.getSettings = function() {
				let I = F.apply(this, arguments);
				return c(I, "mozAutoGainControl", "autoGainControl"), c(I, "mozNoiseSuppression", "noiseSuppression"), I;
			};
		}
		if (L && L.prototype.applyConstraints) {
			let F = L.prototype.applyConstraints;
			L.prototype.applyConstraints = function(I) {
				return this.kind === "audio" && typeof I == "object" && (I = JSON.parse(JSON.stringify(I)), c(I, "autoGainControl", "mozAutoGainControl"), c(I, "noiseSuppression", "mozNoiseSuppression")), F.apply(this, [I]);
			};
		}
	}
}
function shimGetDisplayMedia(c, F) {
	c.navigator.mediaDevices && (c.navigator.mediaDevices && "getDisplayMedia" in c.navigator.mediaDevices || (c.navigator.mediaDevices.getDisplayMedia = function(I) {
		if (!(I && I.video)) {
			let c = new DOMException("getDisplayMedia without video constraints is undefined");
			return c.name = "NotFoundError", c.code = 8, Promise.reject(c);
		}
		return I.video === !0 ? I.video = { mediaSource: F } : I.video.mediaSource = F, c.navigator.mediaDevices.getUserMedia(I);
	}));
}
function shimOnTrack(c) {
	typeof c == "object" && c.RTCTrackEvent && "receiver" in c.RTCTrackEvent.prototype && !("transceiver" in c.RTCTrackEvent.prototype) && Object.defineProperty(c.RTCTrackEvent.prototype, "transceiver", { get() {
		return { receiver: this.receiver };
	} });
}
function shimPeerConnection(c, F) {
	typeof c != "object" || !(c.RTCPeerConnection || c.mozRTCPeerConnection) || (!c.RTCPeerConnection && c.mozRTCPeerConnection && (c.RTCPeerConnection = c.mozRTCPeerConnection), F.version < 53 && [
		"setLocalDescription",
		"setRemoteDescription",
		"addIceCandidate"
	].forEach(function(F) {
		let I = c.RTCPeerConnection.prototype[F], L = { [F]() {
			return arguments[0] = new (F === "addIceCandidate" ? c.RTCIceCandidate : c.RTCSessionDescription)(arguments[0]), I.apply(this, arguments);
		} };
		c.RTCPeerConnection.prototype[F] = L[F];
	}));
}
function shimGetStats(c, F) {
	if (typeof c != "object" || !(c.RTCPeerConnection || c.mozRTCPeerConnection) || F.version >= 151) return;
	let I = {
		inboundrtp: "inbound-rtp",
		outboundrtp: "outbound-rtp",
		candidatepair: "candidate-pair",
		localcandidate: "local-candidate",
		remotecandidate: "remote-candidate"
	}, L = c.RTCPeerConnection.prototype.getStats;
	c.RTCPeerConnection.prototype.getStats = function() {
		let c = Array.prototype.slice.call(arguments), R = c[0], z = c[1], B = c[2];
		return this.signalingState === "closed" ? Promise.resolve(/* @__PURE__ */ new Map()) : L.apply(this, [R || null]).then((c) => {
			if (F.version < 53 && !z) try {
				c.forEach((c) => {
					c.type = I[c.type] || c.type;
				});
			} catch (F) {
				if (F.name !== "TypeError") throw F;
				c.forEach((F, L) => {
					c.set(L, Object.assign({}, F, { type: I[F.type] || F.type }));
				});
			}
			return c;
		}).then(z, B);
	};
}
function shimSenderGetStats(c) {
	if (!(typeof c == "object" && c.RTCPeerConnection && c.RTCRtpSender) || c.RTCRtpSender && "getStats" in c.RTCRtpSender.prototype) return;
	let F = c.RTCPeerConnection.prototype.getSenders;
	F && (c.RTCPeerConnection.prototype.getSenders = function() {
		let c = F.apply(this, []);
		return c.forEach((c) => c._pc = this), c;
	});
	let I = c.RTCPeerConnection.prototype.addTrack;
	I && (c.RTCPeerConnection.prototype.addTrack = function() {
		let c = I.apply(this, arguments);
		return c._pc = this, c;
	}), c.RTCRtpSender.prototype.getStats = function() {
		return this.track ? this._pc.getStats(this.track) : Promise.resolve(/* @__PURE__ */ new Map());
	};
}
function shimReceiverGetStats(c) {
	if (!(typeof c == "object" && c.RTCPeerConnection && c.RTCRtpSender) || c.RTCRtpSender && "getStats" in c.RTCRtpReceiver.prototype) return;
	let F = c.RTCPeerConnection.prototype.getReceivers;
	F && (c.RTCPeerConnection.prototype.getReceivers = function() {
		let c = F.apply(this, []);
		return c.forEach((c) => c._pc = this), c;
	}), wrapPeerConnectionEvent(c, "track", (c) => (c.receiver._pc = c.srcElement, c)), c.RTCRtpReceiver.prototype.getStats = function() {
		return this._pc.getStats(this.track);
	};
}
function shimRemoveStream(c) {
	!c.RTCPeerConnection || "removeStream" in c.RTCPeerConnection.prototype || (c.RTCPeerConnection.prototype.removeStream = function(c) {
		deprecated("removeStream", "removeTrack"), this.getSenders().forEach((F) => {
			F.track && c.getTracks().includes(F.track) && this.removeTrack(F);
		});
	});
}
function shimRTCDataChannel(c) {
	c.DataChannel && !c.RTCDataChannel && (c.RTCDataChannel = c.DataChannel);
}
function shimAddTransceiver(c, F) {
	if (!(typeof c == "object" && c.RTCPeerConnection) || F.version >= 110) return;
	let I = c.RTCPeerConnection.prototype.addTransceiver;
	I && (c.RTCPeerConnection.prototype.addTransceiver = function() {
		this.setParametersPromises = [];
		let c = arguments[1] && arguments[1].sendEncodings;
		c === void 0 && (c = []), c = [...c];
		let F = c.length > 0;
		F && c.forEach((c) => {
			if ("rid" in c && !/^[a-z0-9]{0,16}$/i.test(c.rid)) throw TypeError("Invalid RID value provided.");
			if ("scaleResolutionDownBy" in c && !(parseFloat(c.scaleResolutionDownBy) >= 1)) throw RangeError("scale_resolution_down_by must be >= 1.0");
			if ("maxFramerate" in c && !(parseFloat(c.maxFramerate) >= 0)) throw RangeError("max_framerate must be >= 0.0");
		});
		let L = I.apply(this, arguments);
		if (F) {
			let F = L.sender, I = F.getParameters();
			(!("encodings" in I) || I.encodings.length === 1 && Object.keys(I.encodings[0]).length === 0) && (I.encodings = c, F.sendEncodings = c, this.setParametersPromises.push(F.setParameters(I).then(() => {
				delete F.sendEncodings;
			}).catch(() => {
				delete F.sendEncodings;
			})));
		}
		return L;
	});
}
function shimGetParameters(c, F) {
	if (!(typeof c == "object" && c.RTCRtpSender) || F.version >= 110) return;
	let I = c.RTCRtpSender.prototype.getParameters;
	I && (c.RTCRtpSender.prototype.getParameters = function() {
		let c = I.apply(this, arguments);
		return "encodings" in c || (c.encodings = [].concat(this.sendEncodings || [{}])), c;
	});
}
function shimCreateOffer(c, F) {
	if (!(typeof c == "object" && c.RTCPeerConnection) || F.version >= 110) return;
	let I = c.RTCPeerConnection.prototype.createOffer;
	c.RTCPeerConnection.prototype.createOffer = function() {
		return this.setParametersPromises && this.setParametersPromises.length ? Promise.all(this.setParametersPromises).then(() => I.apply(this, arguments)).finally(() => {
			this.setParametersPromises = [];
		}) : I.apply(this, arguments);
	};
}
function shimCreateAnswer(c, F) {
	if (!(typeof c == "object" && c.RTCPeerConnection) || F.version >= 110) return;
	let I = c.RTCPeerConnection.prototype.createAnswer;
	c.RTCPeerConnection.prototype.createAnswer = function() {
		return this.setParametersPromises && this.setParametersPromises.length ? Promise.all(this.setParametersPromises).then(() => I.apply(this, arguments)).finally(() => {
			this.setParametersPromises = [];
		}) : I.apply(this, arguments);
	};
}
var firefoxShim = /* @__PURE__ */ Object.freeze({
	__proto__: null,
	shimAddTransceiver,
	shimCreateAnswer,
	shimCreateOffer,
	shimGetDisplayMedia,
	shimGetParameters,
	shimGetStats,
	shimGetUserMedia: shimGetUserMedia$1,
	shimOnTrack,
	shimPeerConnection,
	shimRTCDataChannel,
	shimReceiverGetStats,
	shimRemoveStream,
	shimSenderGetStats
});
function shimLocalStreamsAPI(c) {
	if (!(typeof c != "object" || !c.RTCPeerConnection)) {
		if ("getLocalStreams" in c.RTCPeerConnection.prototype || (c.RTCPeerConnection.prototype.getLocalStreams = function() {
			return this._localStreams ||= [], this._localStreams;
		}), !("addStream" in c.RTCPeerConnection.prototype)) {
			let F = c.RTCPeerConnection.prototype.addTrack;
			c.RTCPeerConnection.prototype.addStream = function(c) {
				this._localStreams ||= [], this._localStreams.includes(c) || this._localStreams.push(c), c.getAudioTracks().forEach((I) => F.call(this, I, c)), c.getVideoTracks().forEach((I) => F.call(this, I, c));
			}, c.RTCPeerConnection.prototype.addTrack = function(c) {
				var I = [...arguments].slice(1);
				return I && I.forEach((c) => {
					this._localStreams ? this._localStreams.includes(c) || this._localStreams.push(c) : this._localStreams = [c];
				}), F.apply(this, arguments);
			};
		}
		"removeStream" in c.RTCPeerConnection.prototype || (c.RTCPeerConnection.prototype.removeStream = function(c) {
			this._localStreams ||= [];
			let F = this._localStreams.indexOf(c);
			if (F === -1) return;
			this._localStreams.splice(F, 1);
			let I = c.getTracks();
			this.getSenders().forEach((c) => {
				I.includes(c.track) && this.removeTrack(c);
			});
		});
	}
}
function shimRemoteStreamsAPI(c) {
	if (!(typeof c != "object" || !c.RTCPeerConnection) && ("getRemoteStreams" in c.RTCPeerConnection.prototype || (c.RTCPeerConnection.prototype.getRemoteStreams = function() {
		return this._remoteStreams ? this._remoteStreams : [];
	}), !("onaddstream" in c.RTCPeerConnection.prototype))) {
		Object.defineProperty(c.RTCPeerConnection.prototype, "onaddstream", {
			get() {
				return this._onaddstream;
			},
			set(c) {
				this._onaddstream && (this.removeEventListener("addstream", this._onaddstream), this.removeEventListener("track", this._onaddstreampoly)), this.addEventListener("addstream", this._onaddstream = c), this.addEventListener("track", this._onaddstreampoly = (c) => {
					c.streams.forEach((c) => {
						if (this._remoteStreams ||= [], this._remoteStreams.includes(c)) return;
						this._remoteStreams.push(c);
						let F = new Event("addstream");
						F.stream = c, this.dispatchEvent(F);
					});
				});
			}
		});
		let F = c.RTCPeerConnection.prototype.setRemoteDescription;
		c.RTCPeerConnection.prototype.setRemoteDescription = function() {
			let c = this;
			return this._onaddstreampoly || this.addEventListener("track", this._onaddstreampoly = function(F) {
				F.streams.forEach((F) => {
					if (c._remoteStreams ||= [], c._remoteStreams.indexOf(F) >= 0) return;
					c._remoteStreams.push(F);
					let I = new Event("addstream");
					I.stream = F, c.dispatchEvent(I);
				});
			}), F.apply(c, arguments);
		};
	}
}
function shimCallbacksAPI(c) {
	if (typeof c != "object" || !c.RTCPeerConnection) return;
	let F = c.RTCPeerConnection.prototype, I = F.createOffer, L = F.createAnswer, R = F.setLocalDescription, z = F.setRemoteDescription, B = F.addIceCandidate;
	F.createOffer = function(c, F) {
		let L = arguments.length >= 2 ? arguments[2] : arguments[0], R = I.apply(this, [L]);
		return F ? (R.then(c, F), Promise.resolve()) : R;
	}, F.createAnswer = function(c, F) {
		let I = arguments.length >= 2 ? arguments[2] : arguments[0], R = L.apply(this, [I]);
		return F ? (R.then(c, F), Promise.resolve()) : R;
	};
	let V = function(c, F, I) {
		let L = R.apply(this, [c]);
		return I ? (L.then(F, I), Promise.resolve()) : L;
	};
	F.setLocalDescription = V, V = function(c, F, I) {
		let L = z.apply(this, [c]);
		return I ? (L.then(F, I), Promise.resolve()) : L;
	}, F.setRemoteDescription = V, V = function(c, F, I) {
		let L = B.apply(this, [c]);
		return I ? (L.then(F, I), Promise.resolve()) : L;
	}, F.addIceCandidate = V;
}
function shimGetUserMedia(c) {
	let F = c && c.navigator;
	if (F.mediaDevices && F.mediaDevices.getUserMedia) {
		let c = F.mediaDevices, I = c.getUserMedia.bind(c);
		F.mediaDevices.getUserMedia = (c) => I(shimConstraints(c));
	}
	!F.getUserMedia && F.mediaDevices && F.mediaDevices.getUserMedia && (F.getUserMedia = function(c, I, L) {
		F.mediaDevices.getUserMedia(c).then(I, L);
	}.bind(F));
}
function shimConstraints(c) {
	return c && c.video !== void 0 ? Object.assign({}, c, { video: compactObject(c.video) }) : c;
}
function shimRTCIceServerUrls(c) {
	if (!c.RTCPeerConnection) return;
	let F = c.RTCPeerConnection;
	c.RTCPeerConnection = function(c, I) {
		if (c && c.iceServers) {
			let F = [];
			for (let I = 0; I < c.iceServers.length; I++) {
				let L = c.iceServers[I];
				L.urls === void 0 && L.url ? (deprecated("RTCIceServer.url", "RTCIceServer.urls"), L = JSON.parse(JSON.stringify(L)), L.urls = L.url, delete L.url, F.push(L)) : F.push(c.iceServers[I]);
			}
			c.iceServers = F;
		}
		return new F(c, I);
	}, c.RTCPeerConnection.prototype = F.prototype, "generateCertificate" in F && Object.defineProperty(c.RTCPeerConnection, "generateCertificate", { get() {
		return F.generateCertificate;
	} });
}
function shimTrackEventTransceiver(c) {
	typeof c == "object" && c.RTCTrackEvent && "receiver" in c.RTCTrackEvent.prototype && !("transceiver" in c.RTCTrackEvent.prototype) && Object.defineProperty(c.RTCTrackEvent.prototype, "transceiver", { get() {
		return { receiver: this.receiver };
	} });
}
function shimCreateOfferLegacy(c) {
	let F = c.RTCPeerConnection.prototype.createOffer;
	c.RTCPeerConnection.prototype.createOffer = function(c) {
		if (c) {
			c.offerToReceiveAudio !== void 0 && (c.offerToReceiveAudio = !!c.offerToReceiveAudio);
			let F = this.getTransceivers().find((c) => c.receiver.track.kind === "audio");
			c.offerToReceiveAudio === !1 && F ? F.direction === "sendrecv" ? F.setDirection ? F.setDirection("sendonly") : F.direction = "sendonly" : F.direction === "recvonly" && (F.setDirection ? F.setDirection("inactive") : F.direction = "inactive") : c.offerToReceiveAudio === !0 && !F && this.addTransceiver("audio", { direction: "recvonly" }), c.offerToReceiveVideo !== void 0 && (c.offerToReceiveVideo = !!c.offerToReceiveVideo);
			let I = this.getTransceivers().find((c) => c.receiver.track.kind === "video");
			c.offerToReceiveVideo === !1 && I ? I.direction === "sendrecv" ? I.setDirection ? I.setDirection("sendonly") : I.direction = "sendonly" : I.direction === "recvonly" && (I.setDirection ? I.setDirection("inactive") : I.direction = "inactive") : c.offerToReceiveVideo === !0 && !I && this.addTransceiver("video", { direction: "recvonly" });
		}
		return F.apply(this, arguments);
	};
}
function shimAudioContext(c) {
	typeof c != "object" || c.AudioContext || (c.AudioContext = c.webkitAudioContext);
}
var safariShim = /* @__PURE__ */ Object.freeze({
	__proto__: null,
	shimAudioContext,
	shimCallbacksAPI,
	shimConstraints,
	shimCreateOfferLegacy,
	shimGetUserMedia,
	shimLocalStreamsAPI,
	shimRTCIceServerUrls,
	shimRemoteStreamsAPI,
	shimTrackEventTransceiver
}), sdp$1 = { exports: {} }, hasRequiredSdp;
function requireSdp() {
	return hasRequiredSdp ? sdp$1.exports : (hasRequiredSdp = 1, (function(c) {
		let F = {};
		F.generateIdentifier = function() {
			return Math.random().toString(36).substring(2, 12);
		}, F.localCName = F.generateIdentifier(), F.splitLines = function(c) {
			return c.trim().split("\n").map((c) => c.trim());
		}, F.splitSections = function(c) {
			return c.split("\nm=").map((c, F) => (F > 0 ? "m=" + c : c).trim() + "\r\n");
		}, F.getDescription = function(c) {
			let I = F.splitSections(c);
			return I && I[0];
		}, F.getMediaSections = function(c) {
			let I = F.splitSections(c);
			return I.shift(), I;
		}, F.matchPrefix = function(c, I) {
			return F.splitLines(c).filter((c) => c.indexOf(I) === 0);
		}, F.parseCandidate = function(c) {
			let F;
			F = c.indexOf("a=candidate:") === 0 ? c.substring(12).split(" ") : c.substring(10).split(" ");
			let I = {
				foundation: F[0],
				component: {
					1: "rtp",
					2: "rtcp"
				}[F[1]] || F[1],
				protocol: F[2].toLowerCase(),
				priority: parseInt(F[3], 10),
				ip: F[4],
				address: F[4],
				port: parseInt(F[5], 10),
				type: F[7]
			};
			for (let c = 8; c < F.length; c += 2) switch (F[c]) {
				case "raddr":
					I.relatedAddress = F[c + 1];
					break;
				case "rport":
					I.relatedPort = parseInt(F[c + 1], 10);
					break;
				case "tcptype":
					I.tcpType = F[c + 1];
					break;
				case "ufrag":
					I.ufrag = F[c + 1], I.usernameFragment = F[c + 1];
					break;
				default:
					I[F[c]] === void 0 && (I[F[c]] = F[c + 1]);
					break;
			}
			return I;
		}, F.writeCandidate = function(c) {
			let F = [];
			F.push(c.foundation);
			let I = c.component;
			I === "rtp" ? F.push(1) : I === "rtcp" ? F.push(2) : F.push(I), F.push(c.protocol.toUpperCase()), F.push(c.priority), F.push(c.address || c.ip), F.push(c.port);
			let L = c.type;
			return F.push("typ"), F.push(L), L !== "host" && c.relatedAddress && c.relatedPort !== void 0 && (F.push("raddr"), F.push(c.relatedAddress), F.push("rport"), F.push(c.relatedPort)), c.tcpType && c.protocol.toLowerCase() === "tcp" && (F.push("tcptype"), F.push(c.tcpType)), (c.usernameFragment || c.ufrag) && (F.push("ufrag"), F.push(c.usernameFragment || c.ufrag)), "candidate:" + F.join(" ");
		}, F.parseIceOptions = function(c) {
			return c.substring(14).split(" ");
		}, F.parseRtpMap = function(c) {
			let F = c.substring(9).split(" "), I = { payloadType: parseInt(F.shift(), 10) };
			return F = F[0].split("/"), I.name = F[0], I.clockRate = parseInt(F[1], 10), I.channels = F.length === 3 ? parseInt(F[2], 10) : 1, I.numChannels = I.channels, I;
		}, F.writeRtpMap = function(c) {
			let F = c.payloadType;
			c.preferredPayloadType !== void 0 && (F = c.preferredPayloadType);
			let I = c.channels || c.numChannels || 1;
			return "a=rtpmap:" + F + " " + c.name + "/" + c.clockRate + (I === 1 ? "" : "/" + I) + "\r\n";
		}, F.parseExtmap = function(c) {
			let F = c.substring(9).split(" ");
			return {
				id: parseInt(F[0], 10),
				direction: F[0].indexOf("/") > 0 ? F[0].split("/")[1] : "sendrecv",
				uri: F[1],
				attributes: F.slice(2).join(" ")
			};
		}, F.writeExtmap = function(c) {
			return "a=extmap:" + (c.id || c.preferredId) + (c.direction && c.direction !== "sendrecv" ? "/" + c.direction : "") + " " + c.uri + (c.attributes ? " " + c.attributes : "") + "\r\n";
		}, F.parseFmtp = function(c) {
			let F = {}, I, L = c.substring(c.indexOf(" ") + 1).split(";");
			for (let c = 0; c < L.length; c++) I = L[c].trim().split("="), F[I[0].trim()] = I[1];
			return F;
		}, F.writeFmtp = function(c) {
			let F = "", I = c.payloadType;
			if (c.preferredPayloadType !== void 0 && (I = c.preferredPayloadType), c.parameters && Object.keys(c.parameters).length) {
				let L = [];
				Object.keys(c.parameters).forEach((F) => {
					c.parameters[F] === void 0 ? L.push(F) : L.push(F + "=" + c.parameters[F]);
				}), F += "a=fmtp:" + I + " " + L.join(";") + "\r\n";
			}
			return F;
		}, F.parseRtcpFb = function(c) {
			let F = c.substring(c.indexOf(" ") + 1).split(" ");
			return {
				type: F.shift(),
				parameter: F.join(" ")
			};
		}, F.writeRtcpFb = function(c) {
			let F = "", I = c.payloadType;
			return c.preferredPayloadType !== void 0 && (I = c.preferredPayloadType), c.rtcpFeedback && c.rtcpFeedback.length && c.rtcpFeedback.forEach((c) => {
				F += "a=rtcp-fb:" + I + " " + c.type + (c.parameter && c.parameter.length ? " " + c.parameter : "") + "\r\n";
			}), F;
		}, F.parseSsrcMedia = function(c) {
			let F = c.indexOf(" "), I = { ssrc: parseInt(c.substring(7, F), 10) }, L = c.indexOf(":", F);
			return L > -1 ? (I.attribute = c.substring(F + 1, L), I.value = c.substring(L + 1)) : I.attribute = c.substring(F + 1), I;
		}, F.parseSsrcGroup = function(c) {
			let F = c.substring(13).split(" ");
			return {
				semantics: F.shift(),
				ssrcs: F.map((c) => parseInt(c, 10))
			};
		}, F.getMid = function(c) {
			let I = F.matchPrefix(c, "a=mid:")[0];
			if (I) return I.substring(6);
		}, F.parseFingerprint = function(c) {
			let F = c.substring(14).split(" ");
			return {
				algorithm: F[0].toLowerCase(),
				value: F[1].toUpperCase()
			};
		}, F.getDtlsParameters = function(c, I) {
			return {
				role: "auto",
				fingerprints: F.matchPrefix(c + I, "a=fingerprint:").map(F.parseFingerprint)
			};
		}, F.writeDtlsParameters = function(c, F) {
			let I = "a=setup:" + F + "\r\n";
			return c.fingerprints.forEach((c) => {
				I += "a=fingerprint:" + c.algorithm + " " + c.value + "\r\n";
			}), I;
		}, F.parseCryptoLine = function(c) {
			let F = c.substring(9).split(" ");
			return {
				tag: parseInt(F[0], 10),
				cryptoSuite: F[1],
				keyParams: F[2],
				sessionParams: F.slice(3)
			};
		}, F.writeCryptoLine = function(c) {
			return "a=crypto:" + c.tag + " " + c.cryptoSuite + " " + (typeof c.keyParams == "object" ? F.writeCryptoKeyParams(c.keyParams) : c.keyParams) + (c.sessionParams ? " " + c.sessionParams.join(" ") : "") + "\r\n";
		}, F.parseCryptoKeyParams = function(c) {
			if (c.indexOf("inline:") !== 0) return null;
			let F = c.substring(7).split("|");
			return {
				keyMethod: "inline",
				keySalt: F[0],
				lifeTime: F[1],
				mkiValue: F[2] ? F[2].split(":")[0] : void 0,
				mkiLength: F[2] ? F[2].split(":")[1] : void 0
			};
		}, F.writeCryptoKeyParams = function(c) {
			return c.keyMethod + ":" + c.keySalt + (c.lifeTime ? "|" + c.lifeTime : "") + (c.mkiValue && c.mkiLength ? "|" + c.mkiValue + ":" + c.mkiLength : "");
		}, F.getCryptoParameters = function(c, I) {
			return F.matchPrefix(c + I, "a=crypto:").map(F.parseCryptoLine);
		}, F.getIceParameters = function(c, I) {
			let L = F.matchPrefix(c + I, "a=ice-ufrag:")[0], R = F.matchPrefix(c + I, "a=ice-pwd:")[0];
			return L && R ? {
				usernameFragment: L.substring(12),
				password: R.substring(10)
			} : null;
		}, F.writeIceParameters = function(c) {
			let F = "a=ice-ufrag:" + c.usernameFragment + "\r\na=ice-pwd:" + c.password + "\r\n";
			return c.iceLite && (F += "a=ice-lite\r\n"), F;
		}, F.parseRtpParameters = function(c) {
			let I = {
				codecs: [],
				headerExtensions: [],
				fecMechanisms: [],
				rtcp: []
			}, L = F.splitLines(c)[0].split(" ");
			I.profile = L[2];
			for (let R = 3; R < L.length; R++) {
				let z = L[R], B = F.matchPrefix(c, "a=rtpmap:" + z + " ")[0];
				if (B) {
					let L = F.parseRtpMap(B), R = F.matchPrefix(c, "a=fmtp:" + z + " ");
					switch (L.parameters = R.length ? F.parseFmtp(R[0]) : {}, L.rtcpFeedback = F.matchPrefix(c, "a=rtcp-fb:" + z + " ").map(F.parseRtcpFb), I.codecs.push(L), L.name.toUpperCase()) {
						case "RED":
						case "ULPFEC":
							I.fecMechanisms.push(L.name.toUpperCase());
							break;
					}
				}
			}
			F.matchPrefix(c, "a=extmap:").forEach((c) => {
				I.headerExtensions.push(F.parseExtmap(c));
			});
			let R = F.matchPrefix(c, "a=rtcp-fb:* ").map(F.parseRtcpFb);
			return I.codecs.forEach((c) => {
				R.forEach((F) => {
					c.rtcpFeedback.find((c) => c.type === F.type && c.parameter === F.parameter) || c.rtcpFeedback.push(F);
				});
			}), I;
		}, F.writeRtpDescription = function(c, I) {
			let L = "";
			L += "m=" + c + " ", L += I.codecs.length > 0 ? "9" : "0", L += " " + (I.profile || "UDP/TLS/RTP/SAVPF") + " ", L += I.codecs.map((c) => c.preferredPayloadType === void 0 ? c.payloadType : c.preferredPayloadType).join(" ") + "\r\n", L += "c=IN IP4 0.0.0.0\r\n", L += "a=rtcp:9 IN IP4 0.0.0.0\r\n", I.codecs.forEach((c) => {
				L += F.writeRtpMap(c), L += F.writeFmtp(c), L += F.writeRtcpFb(c);
			});
			let R = 0;
			return I.codecs.forEach((c) => {
				c.maxptime > R && (R = c.maxptime);
			}), R > 0 && (L += "a=maxptime:" + R + "\r\n"), I.headerExtensions && I.headerExtensions.forEach((c) => {
				L += F.writeExtmap(c);
			}), L;
		}, F.parseRtpEncodingParameters = function(c) {
			let I = [], L = F.parseRtpParameters(c), R = L.fecMechanisms.indexOf("RED") !== -1, z = L.fecMechanisms.indexOf("ULPFEC") !== -1, B = F.matchPrefix(c, "a=ssrc:").map((c) => F.parseSsrcMedia(c)).filter((c) => c.attribute === "cname"), V = B.length > 0 && B[0].ssrc, H, U = F.matchPrefix(c, "a=ssrc-group:FID").map((c) => c.substring(17).split(" ").map((c) => parseInt(c, 10)));
			U.length > 0 && U[0].length > 1 && U[0][0] === V && (H = U[0][1]), L.codecs.forEach((c) => {
				if (c.name.toUpperCase() === "RTX" && c.parameters.apt) {
					let F = {
						ssrc: V,
						codecPayloadType: parseInt(c.parameters.apt, 10)
					};
					V && H && (F.rtx = { ssrc: H }), I.push(F), R && (F = JSON.parse(JSON.stringify(F)), F.fec = {
						ssrc: V,
						mechanism: z ? "red+ulpfec" : "red"
					}, I.push(F));
				}
			}), I.length === 0 && V && I.push({ ssrc: V });
			let W = F.matchPrefix(c, "b=");
			return W.length && (W = W[0].indexOf("b=TIAS:") === 0 ? parseInt(W[0].substring(7), 10) : W[0].indexOf("b=AS:") === 0 ? parseInt(W[0].substring(5), 10) * 1e3 * .95 - 2e3 * 8 : void 0, I.forEach((c) => {
				c.maxBitrate = W;
			})), I;
		}, F.parseRtcpParameters = function(c) {
			let I = {}, L = F.matchPrefix(c, "a=ssrc:").map((c) => F.parseSsrcMedia(c)).filter((c) => c.attribute === "cname")[0];
			L && (I.cname = L.value, I.ssrc = L.ssrc);
			let R = F.matchPrefix(c, "a=rtcp-rsize");
			return I.reducedSize = R.length > 0, I.compound = R.length === 0, I.mux = F.matchPrefix(c, "a=rtcp-mux").length > 0, I;
		}, F.writeRtcpParameters = function(c) {
			let F = "";
			return c.reducedSize && (F += "a=rtcp-rsize\r\n"), c.mux && (F += "a=rtcp-mux\r\n"), c.ssrc !== void 0 && c.cname && (F += "a=ssrc:" + c.ssrc + " cname:" + c.cname + "\r\n"), F;
		}, F.parseMsid = function(c) {
			let I, L = F.matchPrefix(c, "a=msid:");
			if (L.length === 1) return I = L[0].substring(7).split(" "), {
				stream: I[0],
				track: I[1]
			};
			let R = F.matchPrefix(c, "a=ssrc:").map((c) => F.parseSsrcMedia(c)).filter((c) => c.attribute === "msid");
			if (R.length > 0) return I = R[0].value.split(" "), {
				stream: I[0],
				track: I[1]
			};
		}, F.parseSctpDescription = function(c) {
			let I = F.parseMLine(c), L = F.matchPrefix(c, "a=max-message-size:"), R;
			L.length > 0 && (R = parseInt(L[0].substring(19), 10)), isNaN(R) && (R = 65536);
			let z = F.matchPrefix(c, "a=sctp-port:");
			if (z.length > 0) return {
				port: parseInt(z[0].substring(12), 10),
				protocol: I.fmt,
				maxMessageSize: R
			};
			let B = F.matchPrefix(c, "a=sctpmap:");
			if (B.length > 0) {
				let c = B[0].substring(10).split(" ");
				return {
					port: parseInt(c[0], 10),
					protocol: c[1],
					maxMessageSize: R
				};
			}
		}, F.writeSctpDescription = function(c, F) {
			let I = [];
			return I = c.protocol === "DTLS/SCTP" ? [
				"m=" + c.kind + " 9 " + c.protocol + " " + F.port + "\r\n",
				"c=IN IP4 0.0.0.0\r\n",
				"a=sctpmap:" + F.port + " " + F.protocol + " 65535\r\n"
			] : [
				"m=" + c.kind + " 9 " + c.protocol + " " + F.protocol + "\r\n",
				"c=IN IP4 0.0.0.0\r\n",
				"a=sctp-port:" + F.port + "\r\n"
			], F.maxMessageSize !== void 0 && I.push("a=max-message-size:" + F.maxMessageSize + "\r\n"), I.join("");
		}, F.generateSessionId = function() {
			return Math.random().toString().substr(2, 22);
		}, F.writeSessionBoilerplate = function(c, I, L) {
			let R, z = I === void 0 ? 2 : I;
			return R = c || F.generateSessionId(), "v=0\r\no=" + (L || "thisisadapterortc") + " " + R + " " + z + " IN IP4 127.0.0.1\r\ns=-\r\nt=0 0\r\n";
		}, F.getDirection = function(c, I) {
			let L = F.splitLines(c);
			for (let c = 0; c < L.length; c++) switch (L[c]) {
				case "a=sendrecv":
				case "a=sendonly":
				case "a=recvonly":
				case "a=inactive": return L[c].substring(2);
			}
			return I ? F.getDirection(I) : "sendrecv";
		}, F.getKind = function(c) {
			return F.splitLines(c)[0].split(" ")[0].substring(2);
		}, F.isRejected = function(c) {
			return c.split(" ", 2)[1] === "0";
		}, F.parseMLine = function(c) {
			let I = F.splitLines(c)[0].substring(2).split(" ");
			return {
				kind: I[0],
				port: parseInt(I[1], 10),
				protocol: I[2],
				fmt: I.slice(3).join(" ")
			};
		}, F.parseOLine = function(c) {
			let I = F.matchPrefix(c, "o=")[0].substring(2).split(" ");
			return {
				username: I[0],
				sessionId: I[1],
				sessionVersion: parseInt(I[2], 10),
				netType: I[3],
				addressType: I[4],
				address: I[5]
			};
		}, F.isValidSDP = function(c) {
			if (typeof c != "string" || c.length === 0) return !1;
			let I = F.splitLines(c);
			for (let c = 0; c < I.length; c++) if (I[c].length < 2 || I[c].charAt(1) !== "=") return !1;
			return !0;
		}, c.exports = F;
	})(sdp$1), sdp$1.exports);
}
var sdpExports = requireSdp(), SDPUtils = /* @__PURE__ */ getDefaultExportFromCjs(sdpExports), sdp = /* @__PURE__ */ _mergeNamespaces({
	__proto__: null,
	default: SDPUtils
}, [sdpExports]);
function shimRTCIceCandidate(c) {
	if (!c.RTCIceCandidate || c.RTCIceCandidate && "foundation" in c.RTCIceCandidate.prototype) return;
	let F = c.RTCIceCandidate;
	c.RTCIceCandidate = function(c) {
		if (typeof c == "object" && c.candidate && c.candidate.indexOf("a=") === 0 && (c = JSON.parse(JSON.stringify(c)), c.candidate = c.candidate.substring(2)), c.candidate && c.candidate.length) {
			let I = new F(c), L = SDPUtils.parseCandidate(c.candidate);
			for (let c in L) c in I || Object.defineProperty(I, c, { value: L[c] });
			return I.toJSON = function() {
				return {
					candidate: I.candidate,
					sdpMid: I.sdpMid,
					sdpMLineIndex: I.sdpMLineIndex,
					usernameFragment: I.usernameFragment
				};
			}, I;
		}
		return new F(c);
	}, c.RTCIceCandidate.prototype = F.prototype, wrapPeerConnectionEvent(c, "icecandidate", (F) => (F.candidate && Object.defineProperty(F, "candidate", {
		value: new c.RTCIceCandidate(F.candidate),
		writable: "false"
	}), F));
}
function shimRTCIceCandidateRelayProtocol(c) {
	!c.RTCIceCandidate || c.RTCIceCandidate && "relayProtocol" in c.RTCIceCandidate.prototype || wrapPeerConnectionEvent(c, "icecandidate", (c) => {
		if (c.candidate) {
			let F = SDPUtils.parseCandidate(c.candidate.candidate);
			F.type === "relay" && (c.candidate.relayProtocol = {
				0: "tls",
				1: "tcp",
				2: "udp"
			}[F.priority >> 24]);
		}
		return c;
	});
}
function shimMaxMessageSize(c, F) {
	if (!c.RTCPeerConnection || F.browser === "chrome" && F.version > 102 || F.browser === "firefox" && F.version >= 113) return;
	"sctp" in c.RTCPeerConnection.prototype || Object.defineProperty(c.RTCPeerConnection.prototype, "sctp", { get() {
		return this._sctp === void 0 ? null : this._sctp;
	} });
	let I = function(c) {
		if (!c || !c.sdp) return !1;
		let F = SDPUtils.splitSections(c.sdp);
		return F.shift(), F.some((c) => {
			let F = SDPUtils.parseMLine(c);
			return F && F.kind === "application" && F.protocol.indexOf("SCTP") !== -1;
		});
	}, L = function(c) {
		let F = c.sdp.match(/mozilla...THIS_IS_SDPARTA-(\d+)/);
		if (F === null || F.length < 2) return -1;
		let I = parseInt(F[1], 10);
		return I === I ? I : -1;
	}, R = function(c) {
		let I = 65536;
		return F.browser === "firefox" && (I = F.version < 57 ? c === -1 ? 16384 : 2147483637 : F.version < 60 ? F.version === 57 ? 65535 : 65536 : 2147483637), I;
	}, z = function(c, I) {
		let L = 65536;
		F.browser === "firefox" && F.version === 57 && (L = 65535);
		let R = SDPUtils.matchPrefix(c.sdp, "a=max-message-size:");
		return R.length > 0 ? L = parseInt(R[0].substring(19), 10) : F.browser === "firefox" && I !== -1 && (L = 2147483637), L;
	}, B = c.RTCPeerConnection.prototype.setRemoteDescription;
	c.RTCPeerConnection.prototype.setRemoteDescription = function() {
		if (this._sctp = null, F.browser === "chrome" && F.version >= 76 && this.getConfiguration().sdpSemantics === "plan-b" && Object.defineProperty(this, "sctp", {
			get() {
				return this._sctp === void 0 ? null : this._sctp;
			},
			enumerable: !0,
			configurable: !0
		}), I(arguments[0])) {
			let c = L(arguments[0]), F = R(c), I = z(arguments[0], c), B;
			B = F === 0 && I === 0 ? Infinity : F === 0 || I === 0 ? Math.max(F, I) : Math.min(F, I);
			let V = {};
			Object.defineProperty(V, "maxMessageSize", { get() {
				return B;
			} }), this._sctp = V;
		}
		return B.apply(this, arguments);
	};
}
function shimSendThrowTypeError(c, F) {
	if (!(c.RTCPeerConnection && "createDataChannel" in c.RTCPeerConnection.prototype) || F.browser === "chrome" && F.version >= 149 || F.browser === "firefox" && F.version > 60) return;
	function I(c, F) {
		let I = c.send;
		c.send = function() {
			let L = arguments[0], R = L.length || L.size || L.byteLength;
			if (c.readyState === "open" && F.sctp && R > F.sctp.maxMessageSize) throw TypeError("Message too large (can send a maximum of " + F.sctp.maxMessageSize + " bytes)");
			return I.apply(c, arguments);
		};
	}
	let L = c.RTCPeerConnection.prototype.createDataChannel;
	c.RTCPeerConnection.prototype.createDataChannel = function() {
		let c = L.apply(this, arguments);
		return I(c, this), c;
	}, wrapPeerConnectionEvent(c, "datachannel", (c) => (I(c.channel, c.target), c));
}
function shimConnectionState(c) {
	if (!c.RTCPeerConnection || "connectionState" in c.RTCPeerConnection.prototype) return;
	let F = c.RTCPeerConnection.prototype;
	Object.defineProperty(F, "connectionState", {
		get() {
			return {
				completed: "connected",
				checking: "connecting"
			}[this.iceConnectionState] || this.iceConnectionState;
		},
		enumerable: !0,
		configurable: !0
	}), Object.defineProperty(F, "onconnectionstatechange", {
		get() {
			return this._onconnectionstatechange || null;
		},
		set(c) {
			this._onconnectionstatechange && (this.removeEventListener("connectionstatechange", this._onconnectionstatechange), delete this._onconnectionstatechange), c && this.addEventListener("connectionstatechange", this._onconnectionstatechange = c);
		},
		enumerable: !0,
		configurable: !0
	}), ["setLocalDescription", "setRemoteDescription"].forEach((c) => {
		let I = F[c];
		F[c] = function() {
			return this._connectionstatechangepoly || (this._connectionstatechangepoly = (c) => {
				let F = c.target;
				if (F._lastConnectionState !== F.connectionState) {
					F._lastConnectionState = F.connectionState;
					let I = new Event("connectionstatechange", c);
					F.dispatchEvent(I);
				}
				return c;
			}, this.addEventListener("iceconnectionstatechange", this._connectionstatechangepoly)), I.apply(this, arguments);
		};
	});
}
function removeExtmapAllowMixed(c, F) {
	if (!c.RTCPeerConnection || F.browser === "chrome" && F.version >= 71 || F.browser === "safari" && F._safariVersion >= 13.1) return;
	let I = c.RTCPeerConnection.prototype.setRemoteDescription;
	c.RTCPeerConnection.prototype.setRemoteDescription = function(F) {
		if (F && F.sdp && F.sdp.indexOf("\na=extmap-allow-mixed") !== -1) {
			let I = F.sdp.split("\n").filter((c) => c.trim() !== "a=extmap-allow-mixed").join("\n");
			c.RTCSessionDescription && F instanceof c.RTCSessionDescription ? arguments[0] = new c.RTCSessionDescription({
				type: F.type,
				sdp: I
			}) : F.sdp = I;
		}
		return I.apply(this, arguments);
	};
}
function shimAddIceCandidateNullOrEmpty(c, F) {
	if (!(c.RTCPeerConnection && c.RTCPeerConnection.prototype)) return;
	let I = c.RTCPeerConnection.prototype.addIceCandidate;
	!I || I.length === 0 || (c.RTCPeerConnection.prototype.addIceCandidate = function() {
		return arguments[0] ? (F.browser === "chrome" && F.version < 78 || F.browser === "firefox" && F.version < 68 || F.browser === "safari") && arguments[0] && arguments[0].candidate === "" ? Promise.resolve() : I.apply(this, arguments) : (arguments[1] && arguments[1].apply(null), Promise.resolve());
	});
}
function shimParameterlessSetLocalDescription(c, F) {
	if (!(c.RTCPeerConnection && c.RTCPeerConnection.prototype)) return;
	let I = c.RTCPeerConnection.prototype.setLocalDescription;
	!I || I.length === 0 || (c.RTCPeerConnection.prototype.setLocalDescription = function() {
		let c = arguments[0] || {};
		if (typeof c != "object" || c.type && c.sdp) return I.apply(this, arguments);
		if (c = {
			type: c.type,
			sdp: c.sdp
		}, !c.type) switch (this.signalingState) {
			case "stable":
			case "have-local-offer":
			case "have-remote-pranswer":
				c.type = "offer";
				break;
			default:
				c.type = "answer";
				break;
		}
		return c.sdp || c.type !== "offer" && c.type !== "answer" ? I.apply(this, [c]) : (c.type === "offer" ? this.createOffer : this.createAnswer).apply(this).then((c) => I.apply(this, [c]));
	});
}
var commonShim = /* @__PURE__ */ Object.freeze({
	__proto__: null,
	removeExtmapAllowMixed,
	shimAddIceCandidateNullOrEmpty,
	shimConnectionState,
	shimMaxMessageSize,
	shimParameterlessSetLocalDescription,
	shimRTCIceCandidate,
	shimRTCIceCandidateRelayProtocol,
	shimSendThrowTypeError
});
function adapterFactory() {
	let c = (arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : {}).window, F = arguments.length > 1 && arguments[1] !== void 0 ? arguments[1] : {
		shimChrome: !0,
		shimFirefox: !0,
		shimSafari: !0
	}, I = log$5, L = detectBrowser(c), R = {
		browserDetails: L,
		commonShim,
		extractVersion,
		disableLog,
		disableWarnings,
		sdp
	};
	switch (L.browser) {
		case "chrome":
			if (!chromeShim || !shimPeerConnection$1 || !F.shimChrome) return I("Chrome shim is not included in this adapter release."), R;
			if (L.version === null) return I("Chrome shim can not determine version, not shimming."), R;
			I("adapter.js shimming chrome."), R.browserShim = chromeShim, shimAddIceCandidateNullOrEmpty(c, L), shimParameterlessSetLocalDescription(c), shimGetUserMedia$2(c, L), shimMediaStream(c), shimPeerConnection$1(c, L), shimOnTrack$1(c, L), shimAddTrackRemoveTrack(c, L), shimGetSendersWithDtmf(c), shimSenderReceiverGetStats(c, L), fixNegotiationNeeded(c, L), shimRTCIceCandidate(c), shimRTCIceCandidateRelayProtocol(c), shimConnectionState(c), shimMaxMessageSize(c, L), shimSendThrowTypeError(c, L), removeExtmapAllowMixed(c, L);
			break;
		case "firefox":
			if (!firefoxShim || !shimPeerConnection || !F.shimFirefox) return I("Firefox shim is not included in this adapter release."), R;
			I("adapter.js shimming firefox."), R.browserShim = firefoxShim, shimAddIceCandidateNullOrEmpty(c, L), shimParameterlessSetLocalDescription(c), shimGetUserMedia$1(c, L), shimPeerConnection(c, L), shimGetStats(c, L), shimOnTrack(c), shimRemoveStream(c), shimSenderGetStats(c), shimReceiverGetStats(c), shimRTCDataChannel(c), shimAddTransceiver(c, L), shimGetParameters(c, L), shimCreateOffer(c, L), shimCreateAnswer(c, L), shimRTCIceCandidate(c), shimConnectionState(c), shimMaxMessageSize(c, L), shimSendThrowTypeError(c, L);
			break;
		case "safari":
			if (!safariShim || !F.shimSafari) return I("Safari shim is not included in this adapter release."), R;
			I("adapter.js shimming safari."), R.browserShim = safariShim, shimAddIceCandidateNullOrEmpty(c, L), shimParameterlessSetLocalDescription(c), shimRTCIceServerUrls(c), shimCreateOfferLegacy(c), shimCallbacksAPI(c), shimLocalStreamsAPI(c), shimRemoteStreamsAPI(c), shimTrackEventTransceiver(c), shimGetUserMedia(c), shimAudioContext(c), shimRTCIceCandidate(c), shimRTCIceCandidateRelayProtocol(c), shimMaxMessageSize(c, L), shimSendThrowTypeError(c, L), removeExtmapAllowMixed(c, L);
			break;
		default:
			I("Unsupported browser!");
			break;
	}
	return R;
}
adapterFactory({ window: typeof window > "u" ? void 0 : window });
var _a, _b, TypedPromise = class extends (_b = Promise) {
	constructor(c) {
		super(c);
	}
	catch(c) {
		return super.catch(c);
	}
	static reject(c) {
		return super.reject(c);
	}
	static all(c) {
		return super.all(c);
	}
	static race(c) {
		return super.race(c);
	}
};
_a = TypedPromise, TypedPromise.resolve = (c) => Reflect.get(_b, "resolve", _a).call(_a, c);
var commonVersionIdentifier = /version\/(\d+(\.?_?\d+)+)/i, browserDetails;
function getBrowser(c) {
	let F = arguments.length > 1 && arguments[1] !== void 0 ? arguments[1] : !0;
	if (c === void 0 && typeof navigator > "u") return;
	let I = (c ?? navigator.userAgent).toLowerCase();
	return (browserDetails === void 0 || F) && (browserDetails = browsersList.find((c) => c.test.test(I))?.describe(I)), browserDetails;
}
var browsersList = [
	{
		test: /firefox|iceweasel|fxios/i,
		describe(c) {
			return {
				name: "Firefox",
				version: getMatch(/(?:firefox|iceweasel|fxios)[\s/](\d+(\.?_?\d+)+)/i, c),
				os: c.toLowerCase().includes("fxios") ? "iOS" : void 0,
				osVersion: getOSVersion(c)
			};
		}
	},
	{
		test: /chrom|crios|crmo/i,
		describe(c) {
			return {
				name: "Chrome",
				version: getMatch(/(?:chrome|chromium|crios|crmo)\/(\d+(\.?_?\d+)+)/i, c),
				os: c.toLowerCase().includes("crios") ? "iOS" : void 0,
				osVersion: getOSVersion(c)
			};
		}
	},
	{
		test: /safari|applewebkit/i,
		describe(c) {
			return {
				name: "Safari",
				version: getMatch(commonVersionIdentifier, c),
				os: c.includes("mobile/") ? "iOS" : "macOS",
				osVersion: getOSVersion(c)
			};
		}
	}
];
function getMatch(c, F) {
	let I = arguments.length > 2 && arguments[2] !== void 0 ? arguments[2] : 1, L = F.match(c);
	return L && L.length >= I && L[I] || "";
}
function getOSVersion(c) {
	return c.includes("mac os") ? getMatch(/\(.+?(\d+_\d+(:?_\d+)?)/, c, 1).replace(/_/g, ".") : void 0;
}
var version = "2.22.4", LivekitError = class extends Error {
	constructor(c, F, I) {
		super(F || "an error has occurred"), this.name = "LiveKitError", this.code = c, I?.cause !== void 0 && (this.cause = I?.cause);
	}
}, LivekitReasonedError = class extends LivekitError {}, ConnectionErrorReason;
(function(c) {
	c[c.NotAllowed = 0] = "NotAllowed", c[c.ServerUnreachable = 1] = "ServerUnreachable", c[c.InternalError = 2] = "InternalError", c[c.Cancelled = 3] = "Cancelled", c[c.LeaveRequest = 4] = "LeaveRequest", c[c.Timeout = 5] = "Timeout", c[c.WebSocket = 6] = "WebSocket", c[c.ServiceNotFound = 7] = "ServiceNotFound";
})(ConnectionErrorReason ||= {});
var ConnectionError = class c extends LivekitReasonedError {
	constructor(c, F, I, L) {
		super(1, c), this.name = "ConnectionError", this.status = I, this.reason = F, this.context = L, this.reasonName = ConnectionErrorReason[F];
	}
	static notAllowed(F, I, L) {
		return new c(F, ConnectionErrorReason.NotAllowed, I, L);
	}
	static timeout(F) {
		return new c(F, ConnectionErrorReason.Timeout);
	}
	static leaveRequest(F, I) {
		return new c(F, ConnectionErrorReason.LeaveRequest, void 0, I);
	}
	static internal(F, I) {
		return new c(F, ConnectionErrorReason.InternalError, void 0, I);
	}
	static cancelled(F) {
		return new c(F, ConnectionErrorReason.Cancelled);
	}
	static serverUnreachable(F, I) {
		return new c(F, ConnectionErrorReason.ServerUnreachable, I);
	}
	static websocket(F, I, L) {
		return new c(F, ConnectionErrorReason.WebSocket, I, L);
	}
	static serviceNotFound(F, I) {
		return new c(F, ConnectionErrorReason.ServiceNotFound, void 0, I);
	}
};
function canFailOverToAnotherRegion(c) {
	return c.reason === ConnectionErrorReason.Cancelled ? !1 : c.reason === ConnectionErrorReason.NotAllowed ? c.status === 403 : !0;
}
var DeviceUnsupportedError = class extends LivekitError {
	constructor(c) {
		super(21, c ?? "device is unsupported"), this.name = "DeviceUnsupportedError";
	}
}, TrackInvalidError = class extends LivekitError {
	constructor(c) {
		super(20, c ?? "track is invalid"), this.name = "TrackInvalidError";
	}
}, UnsupportedServer = class extends LivekitError {
	constructor(c) {
		super(10, c || "unsupported server"), this.name = "UnsupportedServer";
	}
}, UnexpectedConnectionState = class extends LivekitError {
	constructor(c) {
		super(12, c || "unexpected connection state"), this.name = "UnexpectedConnectionState";
	}
}, NegotiationError = class extends LivekitError {
	constructor(c) {
		super(13, c || "unable to negotiate"), this.name = "NegotiationError";
	}
}, PublishDataError = class extends LivekitError {
	constructor(c) {
		super(14, c || "unable to publish data"), this.name = "PublishDataError";
	}
}, PublishTrackError = class extends LivekitError {
	constructor(c, F) {
		super(15, c), this.name = "PublishTrackError", this.status = F;
	}
}, SignalRequestError = class extends LivekitReasonedError {
	constructor(c, F) {
		super(15, c), this.name = "SignalRequestError", this.reason = F, this.reasonName = typeof F == "string" ? F : RequestResponse_Reason[F];
	}
}, DataStreamErrorReason;
(function(c) {
	c[c.AlreadyOpened = 0] = "AlreadyOpened", c[c.AbnormalEnd = 1] = "AbnormalEnd", c[c.DecodeFailed = 2] = "DecodeFailed", c[c.LengthExceeded = 3] = "LengthExceeded", c[c.Incomplete = 4] = "Incomplete", c[c.HandlerAlreadyRegistered = 7] = "HandlerAlreadyRegistered", c[c.EncryptionTypeMismatch = 8] = "EncryptionTypeMismatch", c[c.HeaderTooLarge = 9] = "HeaderTooLarge", c[c.PayloadTooLarge = 10] = "PayloadTooLarge";
})(DataStreamErrorReason ||= {});
var DataStreamError = class extends LivekitReasonedError {
	constructor(c, F) {
		super(16, c), this.name = "DataStreamError", this.reason = F, this.reasonName = DataStreamErrorReason[F];
	}
}, SignalReconnectError = class extends LivekitError {
	constructor(c) {
		super(18, c), this.name = "SignalReconnectError";
	}
}, MediaDeviceFailure;
(function(c) {
	c.PermissionDenied = "PermissionDenied", c.NotFound = "NotFound", c.DeviceInUse = "DeviceInUse", c.Other = "Other";
})(MediaDeviceFailure ||= {}), (function(c) {
	function F(F) {
		if (F && "name" in F) return F.name === "NotFoundError" || F.name === "DevicesNotFoundError" ? c.NotFound : F.name === "NotAllowedError" || F.name === "PermissionDeniedError" ? c.PermissionDenied : F.name === "NotReadableError" || F.name === "TrackStartError" ? c.DeviceInUse : c.Other;
	}
	c.getFailure = F;
})(MediaDeviceFailure ||= {});
var CriticalTimers = class {};
CriticalTimers.setTimeout = function() {
	return setTimeout(...arguments);
}, CriticalTimers.setInterval = function() {
	return setInterval(...arguments);
}, CriticalTimers.clearTimeout = function() {
	return clearTimeout(...arguments);
}, CriticalTimers.clearInterval = function() {
	return clearInterval(...arguments);
};
var RoomEvent;
(function(c) {
	c.Connected = "connected", c.Reconnecting = "reconnecting", c.SignalReconnecting = "signalReconnecting", c.Reconnected = "reconnected", c.Disconnected = "disconnected", c.ConnectionStateChanged = "connectionStateChanged", c.Moved = "moved", c.MediaDevicesChanged = "mediaDevicesChanged", c.ParticipantConnected = "participantConnected", c.ParticipantDisconnected = "participantDisconnected", c.TrackPublished = "trackPublished", c.TrackSubscribed = "trackSubscribed", c.TrackSubscriptionFailed = "trackSubscriptionFailed", c.TrackUnpublished = "trackUnpublished", c.TrackUnsubscribed = "trackUnsubscribed", c.TrackMuted = "trackMuted", c.TrackUnmuted = "trackUnmuted", c.LocalTrackPublished = "localTrackPublished", c.LocalTrackUnpublished = "localTrackUnpublished", c.LocalAudioSilenceDetected = "localAudioSilenceDetected", c.ActiveSpeakersChanged = "activeSpeakersChanged", c.ParticipantMetadataChanged = "participantMetadataChanged", c.ParticipantNameChanged = "participantNameChanged", c.ParticipantAttributesChanged = "participantAttributesChanged", c.ParticipantActive = "participantActive", c.RoomMetadataChanged = "roomMetadataChanged", c.DataReceived = "dataReceived", c.SipDTMFReceived = "sipDTMFReceived", c.TranscriptionReceived = "transcriptionReceived", c.ConnectionQualityChanged = "connectionQualityChanged", c.TrackStreamStateChanged = "trackStreamStateChanged", c.TrackSubscriptionPermissionChanged = "trackSubscriptionPermissionChanged", c.TrackSubscriptionStatusChanged = "trackSubscriptionStatusChanged", c.AudioPlaybackStatusChanged = "audioPlaybackChanged", c.VideoPlaybackStatusChanged = "videoPlaybackChanged", c.MediaDevicesError = "mediaDevicesError", c.ParticipantPermissionsChanged = "participantPermissionsChanged", c.SignalConnected = "signalConnected", c.RecordingStatusChanged = "recordingStatusChanged", c.ParticipantEncryptionStatusChanged = "participantEncryptionStatusChanged", c.EncryptionError = "encryptionError", c.DCBufferStatusChanged = "dcBufferStatusChanged", c.ActiveDeviceChanged = "activeDeviceChanged", c.ChatMessage = "chatMessage", c.LocalTrackSubscribed = "localTrackSubscribed", c.MetricsReceived = "metricsReceived", c.DataTrackPublished = "dataTrackPublished", c.DataTrackUnpublished = "dataTrackUnpublished", c.LocalDataTrackPublished = "localDataTrackPublished", c.LocalDataTrackUnpublished = "localDataTrackUnpublished";
})(RoomEvent ||= {});
var ParticipantEvent;
(function(c) {
	c.TrackPublished = "trackPublished", c.TrackSubscribed = "trackSubscribed", c.TrackSubscriptionFailed = "trackSubscriptionFailed", c.TrackUnpublished = "trackUnpublished", c.TrackUnsubscribed = "trackUnsubscribed", c.TrackMuted = "trackMuted", c.TrackUnmuted = "trackUnmuted", c.LocalTrackPublished = "localTrackPublished", c.LocalTrackUnpublished = "localTrackUnpublished", c.LocalTrackCpuConstrained = "localTrackCpuConstrained", c.LocalSenderCreated = "localSenderCreated", c.ParticipantMetadataChanged = "participantMetadataChanged", c.ParticipantNameChanged = "participantNameChanged", c.DataReceived = "dataReceived", c.SipDTMFReceived = "sipDTMFReceived", c.TranscriptionReceived = "transcriptionReceived", c.IsSpeakingChanged = "isSpeakingChanged", c.ConnectionQualityChanged = "connectionQualityChanged", c.TrackStreamStateChanged = "trackStreamStateChanged", c.TrackSubscriptionPermissionChanged = "trackSubscriptionPermissionChanged", c.TrackSubscriptionStatusChanged = "trackSubscriptionStatusChanged", c.TrackCpuConstrained = "trackCpuConstrained", c.MediaDevicesError = "mediaDevicesError", c.AudioStreamAcquired = "audioStreamAcquired", c.ParticipantPermissionsChanged = "participantPermissionsChanged", c.PCTrackAdded = "pcTrackAdded", c.AttributesChanged = "attributesChanged", c.LocalTrackSubscribed = "localTrackSubscribed", c.ChatMessage = "chatMessage", c.Active = "active";
})(ParticipantEvent ||= {});
var EngineEvent;
(function(c) {
	c.TransportsCreated = "transportsCreated", c.Connected = "connected", c.Disconnected = "disconnected", c.Resuming = "resuming", c.Resumed = "resumed", c.Restarting = "restarting", c.Restarted = "restarted", c.SignalResumed = "signalResumed", c.SignalRestarted = "signalRestarted", c.Closing = "closing", c.MediaTrackAdded = "mediaTrackAdded", c.ActiveSpeakersUpdate = "activeSpeakersUpdate", c.DataPacketReceived = "dataPacketReceived", c.RTPVideoMapUpdate = "rtpVideoMapUpdate", c.DCBufferStatusChanged = "dcBufferStatusChanged", c.ParticipantUpdate = "participantUpdate", c.RoomUpdate = "roomUpdate", c.SpeakersChanged = "speakersChanged", c.StreamStateChanged = "streamStateChanged", c.ConnectionQualityUpdate = "connectionQualityUpdate", c.SubscriptionError = "subscriptionError", c.SubscriptionPermissionUpdate = "subscriptionPermissionUpdate", c.RemoteMute = "remoteMute", c.SubscribedQualityUpdate = "subscribedQualityUpdate", c.LocalTrackUnpublished = "localTrackUnpublished", c.LocalTrackSubscribed = "localTrackSubscribed", c.Offline = "offline", c.SignalRequestResponse = "signalRequestResponse", c.SignalConnected = "signalConnected", c.RoomMoved = "roomMoved", c.PublishDataTrackResponse = "publishDataTrackResponse", c.UnPublishDataTrackResponse = "unPublishDataTrackResponse", c.DataTrackSubscriberHandles = "dataTrackSubscriberHandles", c.DataTrackPacketReceived = "dataTrackPacketReceived", c.Joined = "joined", c.TokenRefreshed = "tokenRefreshed", c.ServerRegionsReported = "serverRegionsReported", c.RequestSubscribedCodecRefresh = "requestSubscribedCodecRefresh";
})(EngineEvent ||= {});
var TrackEvent;
(function(c) {
	c.Message = "message", c.Muted = "muted", c.Unmuted = "unmuted", c.Restarted = "restarted", c.Ended = "ended", c.Subscribed = "subscribed", c.Unsubscribed = "unsubscribed", c.CpuConstrained = "cpuConstrained", c.UpdateSettings = "updateSettings", c.UpdateSubscription = "updateSubscription", c.AudioPlaybackStarted = "audioPlaybackStarted", c.AudioPlaybackFailed = "audioPlaybackFailed", c.AudioSilenceDetected = "audioSilenceDetected", c.VisibilityChanged = "visibilityChanged", c.VideoDimensionsChanged = "videoDimensionsChanged", c.VideoPlaybackStarted = "videoPlaybackStarted", c.VideoPlaybackFailed = "videoPlaybackFailed", c.ElementAttached = "elementAttached", c.ElementDetached = "elementDetached", c.UpstreamPaused = "upstreamPaused", c.UpstreamResumed = "upstreamResumed", c.SubscriptionPermissionChanged = "subscriptionPermissionChanged", c.SubscriptionStatusChanged = "subscriptionStatusChanged", c.SubscriptionFailed = "subscriptionFailed", c.TrackProcessorUpdate = "trackProcessorUpdate", c.AudioTrackFeatureUpdate = "audioTrackFeatureUpdate", c.TranscriptionReceived = "transcriptionReceived", c.TimeSyncUpdate = "timeSyncUpdate", c.PreConnectBufferFlushed = "preConnectBufferFlushed";
})(TrackEvent ||= {});
function compact(c) {
	let F = {};
	for (let L of Object.entries(c)) {
		var I = _slicedToArray(L, 2);
		let c = I[0], R = I[1];
		R !== void 0 && (F[c] = R);
	}
	return F;
}
function resolution(c, F) {
	return c && F ? `${c}x${F}` : void 0;
}
function round(c) {
	return Math.round(c * 1e4) / 1e4;
}
function jitterBuffer(c) {
	let F = c.jitterBufferDelay, I = c.jitterBufferEmittedCount;
	return F !== void 0 && I ? round(F / I) : void 0;
}
function playoutDelay(c, F) {
	if (c.playoutDelay !== void 0) return round(c.playoutDelay);
	let I = F?.totalPlayoutDelay, L = F?.totalSamplesCount;
	return I !== void 0 && L ? round(I / L) : void 0;
}
function summarizeStatsReport(c) {
	let F = /* @__PURE__ */ new Map(), I = [], L = [], R = [], z;
	c.forEach((c) => F.set(c.id, c));
	let B = (c) => c.codecId ? F.get(c.codecId)?.mimeType : void 0, V = (c, I) => c[I] ? F.get(c[I]) : void 0;
	c.forEach((c) => {
		switch (c.type) {
			case "inbound-rtp": {
				let F = V(c, "playoutId");
				L.push(compact({
					kind: c.kind,
					ssrc: c.ssrc,
					mid: c.mid,
					trackId: c.trackIdentifier,
					codec: B(c),
					decoder: c.decoderImplementation,
					resolution: resolution(c.frameWidth, c.frameHeight),
					fps: c.framesPerSecond,
					bytesReceived: c.bytesReceived,
					packetsReceived: c.packetsReceived,
					packetsLost: c.packetsLost,
					packetsDiscarded: c.packetsDiscarded,
					framesReceived: c.framesReceived,
					framesDecoded: c.framesDecoded,
					framesDropped: c.framesDropped,
					keyFramesDecoded: c.keyFramesDecoded,
					freezeCount: c.freezeCount,
					totalFreezesDuration: c.totalFreezesDuration,
					pauseCount: c.pauseCount,
					nackCount: c.nackCount,
					pliCount: c.pliCount,
					firCount: c.firCount,
					jitter: c.jitter,
					jitterBuffer: jitterBuffer(c),
					playoutDelay: playoutDelay(c, F),
					audioLevel: c.audioLevel,
					totalSamplesReceived: c.totalSamplesReceived,
					concealedSamples: c.concealedSamples
				}));
				break;
			}
			case "outbound-rtp": {
				let F = V(c, "remoteId"), I = V(c, "mediaSourceId");
				R.push(compact({
					kind: c.kind,
					ssrc: c.ssrc,
					mid: c.mid,
					rid: c.rid,
					trackId: I?.trackIdentifier,
					active: c.active,
					codec: B(c),
					encoder: c.encoderImplementation,
					resolution: resolution(c.frameWidth, c.frameHeight),
					fps: c.framesPerSecond,
					captureResolution: resolution(I?.width, I?.height),
					captureFps: I?.framesPerSecond,
					audioLevel: I?.audioLevel,
					targetBitrate: c.targetBitrate,
					bytesSent: c.bytesSent,
					packetsSent: c.packetsSent,
					retransmittedPacketsSent: c.retransmittedPacketsSent,
					framesEncoded: c.framesEncoded,
					keyFramesEncoded: c.keyFramesEncoded,
					limitedBy: c.qualityLimitationReason === "none" ? void 0 : c.qualityLimitationReason,
					nackCount: c.nackCount,
					pliCount: c.pliCount,
					firCount: c.firCount,
					remotePacketsLost: F?.packetsLost,
					remoteFractionLost: F?.fractionLost,
					remoteJitter: F?.jitter,
					remoteRoundTripTime: F?.roundTripTime
				}));
				break;
			}
			case "transport":
				z = c;
				break;
			case "candidate-pair":
				I.push(c);
				break;
		}
	});
	let H = z?.selectedCandidatePairId, U = (H ? F.get(H) : void 0) ?? I.find((c) => c.selected) ?? I.find((c) => c.nominated), W = U?.localCandidateId ? F.get(U.localCandidateId) : void 0, G = U?.remoteCandidateId ? F.get(U.remoteCandidateId) : void 0, K = compact({
		ice: z?.iceState,
		dtls: z?.dtlsState,
		route: W && G ? `${W.candidateType}/${W.protocol} -> ${G.candidateType}` : void 0,
		network: W?.networkType,
		currentRoundTripTime: U?.currentRoundTripTime,
		availableOutgoingBitrate: U?.availableOutgoingBitrate,
		availableIncomingBitrate: U?.availableIncomingBitrate,
		bytesSent: U?.bytesSent,
		bytesReceived: U?.bytesReceived,
		candidatePairChanges: z?.selectedCandidatePairChanges
	});
	return {
		connection: Object.keys(K).length > 0 ? K : void 0,
		outbound: R.length > 0 ? R : void 0,
		inbound: L.length > 0 ? L : void 0
	};
}
function cloneDeep$1(c) {
	return c === void 0 ? c : typeof structuredClone == "function" ? typeof c == "object" && c ? structuredClone(Object.assign({}, c)) : structuredClone(c) : JSON.parse(JSON.stringify(c));
}
var VideoPreset = class {
	constructor(c, F, I, L, R) {
		if (typeof c == "object") this.width = c.width, this.height = c.height, this.aspectRatio = c.aspectRatio, this.encoding = {
			maxBitrate: c.maxBitrate,
			maxFramerate: c.maxFramerate,
			priority: c.priority
		};
		else if (F !== void 0 && I !== void 0) this.width = c, this.height = F, this.aspectRatio = c / F, this.encoding = {
			maxBitrate: I,
			maxFramerate: L,
			priority: R
		};
		else throw TypeError("Unsupported options: provide at least width, height and maxBitrate");
	}
	get resolution() {
		return {
			width: this.width,
			height: this.height,
			frameRate: this.encoding.maxFramerate,
			aspectRatio: this.aspectRatio
		};
	}
}, backupVideoCodecs = ["vp8", "h264"], videoCodecs = [
	"vp8",
	"h264",
	"vp9",
	"av1",
	"h265"
];
function isBackupVideoCodec(c) {
	return !!backupVideoCodecs.find((F) => F === c);
}
var isBackupCodec = isBackupVideoCodec, BackupCodecPolicy;
(function(c) {
	c[c.PREFER_REGRESSION = 0] = "PREFER_REGRESSION", c[c.SIMULCAST = 1] = "SIMULCAST", c[c.REGRESSION = 2] = "REGRESSION";
})(BackupCodecPolicy ||= {});
var AudioPresets;
(function(c) {
	c.telephone = { maxBitrate: 12e3 }, c.speech = { maxBitrate: 24e3 }, c.music = { maxBitrate: 48e3 }, c.musicStereo = { maxBitrate: 64e3 }, c.musicHighQuality = { maxBitrate: 96e3 }, c.musicHighQualityStereo = { maxBitrate: 128e3 };
})(AudioPresets ||= {});
var VideoPresets = {
	h90: new VideoPreset(160, 90, 9e4, 20),
	h180: new VideoPreset(320, 180, 16e4, 20),
	h216: new VideoPreset(384, 216, 18e4, 20),
	h360: new VideoPreset(640, 360, 45e4, 20),
	h540: new VideoPreset(960, 540, 8e5, 25),
	h720: new VideoPreset(1280, 720, 17e5, 30),
	h1080: new VideoPreset(1920, 1080, 3e6, 30),
	h1440: new VideoPreset(2560, 1440, 5e6, 30),
	h2160: new VideoPreset(3840, 2160, 8e6, 30)
}, VideoPresets43 = {
	h120: new VideoPreset(160, 120, 7e4, 20),
	h180: new VideoPreset(240, 180, 125e3, 20),
	h240: new VideoPreset(320, 240, 14e4, 20),
	h360: new VideoPreset(480, 360, 33e4, 20),
	h480: new VideoPreset(640, 480, 5e5, 20),
	h540: new VideoPreset(720, 540, 6e5, 25),
	h720: new VideoPreset(960, 720, 13e5, 30),
	h1080: new VideoPreset(1440, 1080, 23e5, 30),
	h1440: new VideoPreset(1920, 1440, 38e5, 30)
}, ScreenSharePresets = {
	h360fps3: new VideoPreset(640, 360, 2e5, 3, "medium"),
	h360fps15: new VideoPreset(640, 360, 4e5, 15, "medium"),
	h720fps5: new VideoPreset(1280, 720, 8e5, 5, "medium"),
	h720fps15: new VideoPreset(1280, 720, 15e5, 15, "medium"),
	h720fps30: new VideoPreset(1280, 720, 2e6, 30, "medium"),
	h1080fps15: new VideoPreset(1920, 1080, 25e5, 15, "medium"),
	h1080fps30: new VideoPreset(1920, 1080, 5e6, 30, "medium"),
	original: new VideoPreset(0, 0, 7e6, 30, "medium")
};
function mergeDefaultOptions(c, F, I) {
	var L, R;
	let z = extractProcessorsFromOptions(c ?? {}), B = z.optionsWithoutProcessor, V = z.audioProcessor, H = z.videoProcessor, U = F?.processor, W = I?.processor, G = B ?? {};
	return G.audio === !0 && (G.audio = {}), G.video === !0 && (G.video = {}), G.audio && (mergeObjectWithoutOverwriting(G.audio, F), (L = G.audio).deviceId ?? (L.deviceId = { ideal: "default" }), (V || U) && (G.audio.processor = V ?? U)), G.video && (mergeObjectWithoutOverwriting(G.video, I), (R = G.video).deviceId ?? (R.deviceId = { ideal: "default" }), (H || W) && (G.video.processor = H ?? W)), G;
}
function mergeObjectWithoutOverwriting(c, F) {
	return Object.keys(F).forEach((I) => {
		c[I] === void 0 && (c[I] = F[I]);
	}), c;
}
function constraintsForOptions(c) {
	var F, I;
	let L = {};
	if (c.video) if (typeof c.video == "object") {
		let I = {}, R = I, z = c.video;
		Object.keys(z).forEach((c) => {
			switch (c) {
				case "resolution":
					mergeObjectWithoutOverwriting(R, z.resolution);
					break;
				default: R[c] = z[c];
			}
		}), L.video = I, (F = L.video).deviceId ?? (F.deviceId = { ideal: "default" });
	} else L.video = c.video ? { deviceId: { ideal: "default" } } : !1;
	else L.video = !1;
	return c.audio ? typeof c.audio == "object" ? (L.audio = c.audio, (I = L.audio).deviceId ?? (I.deviceId = { ideal: "default" })) : L.audio = { deviceId: { ideal: "default" } } : L.audio = !1, L;
}
function detectSilence(c) {
	return __awaiter(this, arguments, void 0, function(c) {
		let F = arguments.length > 1 && arguments[1] !== void 0 ? arguments[1] : 200;
		return function* () {
			let I = getNewAudioContext();
			if (I) {
				let L = I.createAnalyser();
				L.fftSize = 2048;
				let R = L.frequencyBinCount, z = new Uint8Array(R);
				I.createMediaStreamSource(new MediaStream([c.mediaStreamTrack])).connect(L), yield sleep(F), L.getByteTimeDomainData(z);
				let B = z.some((c) => c !== 128 && c !== 0);
				return I.close(), !B;
			}
			return !1;
		}();
	});
}
function getNewAudioContext() {
	let c = typeof window < "u" && (window.AudioContext || window.webkitAudioContext);
	if (c) {
		let F = new c({ latencyHint: "interactive" });
		if (F.state === "suspended" && typeof window < "u" && window.document?.body) {
			let c = () => __awaiter(this, void 0, void 0, function* () {
				var I;
				try {
					F.state === "suspended" && (yield F.resume());
				} catch (c) {
					console.warn("Error trying to auto-resume audio context", c);
				} finally {
					(I = window.document.body) == null || I.removeEventListener("click", c);
				}
			});
			F.addEventListener("statechange", () => {
				var I;
				F.state === "closed" && ((I = window.document.body) == null || I.removeEventListener("click", c));
			}), window.document.body.addEventListener("click", c);
		}
		return F;
	}
}
function kindToSource(c) {
	return c === "audioinput" ? Track.Source.Microphone : c === "videoinput" ? Track.Source.Camera : Track.Source.Unknown;
}
function sourceToKind(c) {
	if (c === Track.Source.Microphone) return "audioinput";
	if (c === Track.Source.Camera) return "videoinput";
}
function screenCaptureToDisplayMediaStreamOptions(c) {
	let F = c.video ?? !0;
	return c.resolution && c.resolution.width > 0 && c.resolution.height > 0 && (F = typeof F == "boolean" ? {} : F, F = isSafari() ? Object.assign(Object.assign({}, F), {
		width: { max: c.resolution.width },
		height: { max: c.resolution.height },
		frameRate: c.resolution.frameRate
	}) : Object.assign(Object.assign({}, F), {
		width: { ideal: c.resolution.width },
		height: { ideal: c.resolution.height },
		frameRate: c.resolution.frameRate
	})), {
		audio: c.audio ?? !1,
		video: F,
		controller: c.controller,
		selfBrowserSurface: c.selfBrowserSurface,
		surfaceSwitching: c.surfaceSwitching,
		systemAudio: c.systemAudio,
		preferCurrentTab: c.preferCurrentTab
	};
}
function mimeTypeToVideoCodecString(c) {
	return c.split("/")[1].toLowerCase();
}
function getTrackPublicationInfo(c) {
	let F = [];
	return c.forEach((c) => {
		c.track !== void 0 && F.push(new TrackPublishedResponse({
			cid: c.track.mediaStreamID,
			track: c.trackInfo
		}));
	}), F;
}
function getLogContextFromTrack(c) {
	return "mediaStreamTrack" in c ? {
		trackID: c.sid,
		source: c.source,
		muted: c.isMuted,
		enabled: c.mediaStreamTrack.enabled,
		kind: c.kind,
		streamID: c.mediaStreamID,
		streamTrackID: c.mediaStreamTrack.id
	} : {
		trackID: c.trackSid,
		enabled: c.isEnabled,
		muted: c.isMuted,
		trackInfo: Object.assign({
			mimeType: c.mimeType,
			name: c.trackName,
			encrypted: c.isEncrypted,
			kind: c.kind,
			source: c.source
		}, c.track ? getLogContextFromTrack(c.track) : {})
	};
}
function supportsSynchronizationSources() {
	return typeof RTCRtpReceiver < "u" && typeof RTCRtpReceiver.prototype.getSynchronizationSources == "function";
}
function diffAttributes(c, F) {
	c === void 0 && (c = {}), F === void 0 && (F = {});
	let I = [...Object.keys(F), ...Object.keys(c)], L = {};
	for (let R of I) c[R] !== F[R] && (L[R] = F[R] ?? "");
	return L;
}
function extractProcessorsFromOptions(c) {
	let F = Object.assign({}, c), I, L;
	return typeof F.audio == "object" && F.audio.processor && (I = F.audio.processor, F.audio = Object.assign(Object.assign({}, F.audio), { processor: void 0 })), typeof F.video == "object" && F.video.processor && (L = F.video.processor, F.video = Object.assign(Object.assign({}, F.video), { processor: void 0 })), {
		audioProcessor: I,
		videoProcessor: L,
		optionsWithoutProcessor: cloneDeep$1(F)
	};
}
function getTrackSourceFromProto(c) {
	switch (c) {
		case TrackSource.CAMERA: return Track.Source.Camera;
		case TrackSource.MICROPHONE: return Track.Source.Microphone;
		case TrackSource.SCREEN_SHARE: return Track.Source.ScreenShare;
		case TrackSource.SCREEN_SHARE_AUDIO: return Track.Source.ScreenShareAudio;
		default: return Track.Source.Unknown;
	}
}
function areDimensionsSmaller(c, F) {
	return c.width * c.height < F.width * F.height;
}
function layerDimensionsFor(c, F) {
	return c.layers?.find((c) => c.quality === F);
}
function waitForFirstVideoFrame(c, F) {
	return __awaiter(this, arguments, void 0, function(c, F) {
		let I = arguments.length > 2 && arguments[2] !== void 0 ? arguments[2] : [];
		return function* () {
			var L;
			if (typeof document > "u" || c.readyState === "ended" || c.muted || !c.enabled) return !1;
			let R = typeof HTMLVideoElement.prototype.requestVideoFrameCallback == "function", z = I.find((F) => F instanceof HTMLVideoElement && F.srcObject instanceof MediaStream && F.srcObject.getVideoTracks().includes(c) && (R || F.readyState < 2)), B = z ?? document.createElement("video");
			z || (B.playsInline = !0, B.muted = !0, B.srcObject = new MediaStream([c]), B.play().catch((c) => {
				livekitLogger.debug("could not play element while waiting for the first video frame", { error: c });
			}));
			let V, H, U;
			try {
				return yield new Promise((c) => {
					V = setTimeout(() => c(!1), F), R ? H = B.requestVideoFrameCallback(() => c(!0)) : (U = () => c(!0), B.addEventListener("loadeddata", U));
				});
			} finally {
				clearTimeout(V), H !== void 0 && ((L = B.cancelVideoFrameCallback) == null || L.call(B, H)), U && B.removeEventListener("loadeddata", U), z || (B.pause(), B.srcObject = null);
			}
		}();
	});
}
var BACKGROUND_REACTION_DELAY = 5e3, recycledElements = [], VideoQuality;
(function(c) {
	c[c.LOW = 0] = "LOW", c[c.MEDIUM = 1] = "MEDIUM", c[c.HIGH = 2] = "HIGH";
})(VideoQuality ||= {});
var Track = class c extends eventsExports.EventEmitter {
	get streamState() {
		return this._streamState;
	}
	setStreamState(c) {
		this._streamState !== c && this.log.debug(`stream state changed: ${this._streamState} -> ${c}`), this._streamState = c;
	}
	constructor(F, I) {
		let L = arguments.length > 2 && arguments[2] !== void 0 ? arguments[2] : {};
		super(), this.attachedElements = [], this.isMuted = !1, this._streamState = c.StreamState.Active, this.isInBackground = !1, this._currentBitrate = 0, this.finalStatsLogged = !1, this.log = livekitLogger, this.appVisibilityChangedListener = () => {
			this.backgroundTimeout && clearTimeout(this.backgroundTimeout), document.visibilityState === "hidden" ? this.backgroundTimeout = setTimeout(() => this.handleAppVisibilityChanged(), BACKGROUND_REACTION_DELAY) : this.handleAppVisibilityChanged();
		}, this.loggerContextCb = L.loggerContextCb, this.log = getLogger(L.loggerName ?? LoggerNames.Track, () => this.logContext), this.setMaxListeners(100), this.kind = I, this._mediaStreamTrack = F, this._mediaStreamID = F.id, this.source = c.Source.Unknown;
	}
	get logContext() {
		return Object.assign(Object.assign({}, this.loggerContextCb?.call(this)), getLogContextFromTrack(this));
	}
	get currentBitrate() {
		return this._currentBitrate;
	}
	get mediaStreamTrack() {
		return this._mediaStreamTrack;
	}
	get mediaStreamID() {
		return this._mediaStreamID;
	}
	attach(F) {
		let I = "audio";
		this.kind === c.Kind.Video && (I = "video"), this.attachedElements.length === 0 && this.kind === c.Kind.Video && this.addAppVisibilityListener(), F || (I === "audio" && (recycledElements.forEach((c) => {
			c.parentElement === null && !F && (F = c);
		}), F && recycledElements.splice(recycledElements.indexOf(F), 1)), F ||= document.createElement(I)), this.attachedElements.includes(F) || this.attachedElements.push(F), attachToElement(this.mediaStreamTrack, F);
		let L = F.srcObject.getTracks(), R = L.some((c) => c.kind === "audio");
		return F.play().then(() => {
			this.emit(R ? TrackEvent.AudioPlaybackStarted : TrackEvent.VideoPlaybackStarted);
		}).catch((c) => {
			c.name === "NotAllowedError" ? this.emit(R ? TrackEvent.AudioPlaybackFailed : TrackEvent.VideoPlaybackFailed, c) : c.name === "AbortError" ? this.log.debug(`${R ? "audio" : "video"} playback aborted, likely due to new play request`) : this.log.warn(`could not playback ${R ? "audio" : "video"}`, { error: c }), R && F && L.some((c) => c.kind === "video") && c.name === "NotAllowedError" && (F.muted = !0, F.play().catch(() => {}));
		}), this.emit(TrackEvent.ElementAttached, F), F;
	}
	detach(c) {
		try {
			if (c) {
				detachTrack(this.mediaStreamTrack, c);
				let F = this.attachedElements.indexOf(c);
				return F >= 0 && (this.attachedElements.splice(F, 1), this.recycleElement(c), this.emit(TrackEvent.ElementDetached, c)), c;
			}
			let F = [];
			return this.attachedElements.forEach((c) => {
				detachTrack(this.mediaStreamTrack, c), F.push(c), this.recycleElement(c), this.emit(TrackEvent.ElementDetached, c);
			}), this.attachedElements = [], F;
		} finally {
			this.attachedElements.length === 0 && this.removeAppVisibilityListener();
		}
	}
	stop() {
		this.log.debug("stopping track"), this.stopMonitor(), this._mediaStreamTrack.stop();
	}
	enable() {
		this._mediaStreamTrack.enabled = !0;
	}
	disable() {
		this._mediaStreamTrack.enabled = !1;
	}
	stopMonitor() {
		this.monitorInterval && clearInterval(this.monitorInterval), this.timeSyncHandle !== void 0 && (cancelAnimationFrame(this.timeSyncHandle), this.timeSyncHandle = void 0), this.logFinalStats();
	}
	logFinalStats() {
		this.finalStatsLogged || (this.finalStatsLogged = !0, this.getRTCStatsReport().then((c) => {
			c && this.log.info("final track stats", summarizeStatsReport(c));
		}).catch((c) => this.log.debug("could not collect final track stats", { error: c })));
	}
	updateLoggerOptions(c) {
		c.loggerContextCb && (this.loggerContextCb = c.loggerContextCb), c.loggerName && (this.log = getLogger(c.loggerName, () => this.logContext));
	}
	recycleElement(c) {
		if (c instanceof HTMLAudioElement) {
			let F = !0;
			c.pause(), recycledElements.forEach((c) => {
				c.parentElement || (F = !1);
			}), F && recycledElements.push(c);
		}
	}
	handleAppVisibilityChanged() {
		return __awaiter(this, void 0, void 0, function* () {
			this.isInBackground = document.visibilityState === "hidden", !this.isInBackground && this.kind === c.Kind.Video && setTimeout(() => this.attachedElements.forEach((c) => c.play().catch(() => {})), 0);
		});
	}
	addAppVisibilityListener() {
		isWeb() ? (this.isInBackground = document.visibilityState === "hidden", document.addEventListener("visibilitychange", this.appVisibilityChangedListener)) : this.isInBackground = !1;
	}
	removeAppVisibilityListener() {
		isWeb() && document.removeEventListener("visibilitychange", this.appVisibilityChangedListener);
	}
};
function attachToElement(c, F) {
	let I;
	I = F.srcObject instanceof MediaStream ? F.srcObject : new MediaStream();
	let L;
	L = c.kind === "audio" ? I.getAudioTracks() : I.getVideoTracks(), L.includes(c) || (L.forEach((c) => {
		I.removeTrack(c);
	}), I.addTrack(c)), (!isSafari() || !(F instanceof HTMLVideoElement)) && (F.autoplay = !0), F.muted = I.getAudioTracks().length === 0, F instanceof HTMLVideoElement && (F.playsInline = !0), F.srcObject !== I && (F.srcObject = I, (isSafari() || isFireFox()) && F instanceof HTMLVideoElement && setTimeout(() => {
		F.srcObject = I, F.play().catch(() => {});
	}, 0));
}
function detachTrack(c, F) {
	if (F.srcObject instanceof MediaStream) {
		let I = F.srcObject;
		I.removeTrack(c), I.getTracks().length > 0 ? F.srcObject = I : F.srcObject = null;
	}
}
(function(c) {
	let F;
	(function(c) {
		c.Audio = "audio", c.Video = "video", c.Unknown = "unknown";
	})(F = c.Kind ||= {});
	let I;
	(function(c) {
		c.Camera = "camera", c.Microphone = "microphone", c.ScreenShare = "screen_share", c.ScreenShareAudio = "screen_share_audio", c.Unknown = "unknown";
	})(I = c.Source ||= {});
	let L;
	(function(c) {
		c.Active = "active", c.Paused = "paused", c.Unknown = "unknown";
	})(L = c.StreamState ||= {});
	function R(c) {
		switch (c) {
			case F.Audio: return TrackType.AUDIO;
			case F.Video: return TrackType.VIDEO;
			default: return TrackType.DATA;
		}
	}
	c.kindToProto = R;
	function z(c) {
		switch (c) {
			case TrackType.AUDIO: return F.Audio;
			case TrackType.VIDEO: return F.Video;
			default: return F.Unknown;
		}
	}
	c.kindFromProto = z;
	function B(c) {
		switch (c) {
			case I.Camera: return TrackSource.CAMERA;
			case I.Microphone: return TrackSource.MICROPHONE;
			case I.ScreenShare: return TrackSource.SCREEN_SHARE;
			case I.ScreenShareAudio: return TrackSource.SCREEN_SHARE_AUDIO;
			default: return TrackSource.UNKNOWN;
		}
	}
	c.sourceToProto = B;
	function V(c) {
		switch (c) {
			case TrackSource.CAMERA: return I.Camera;
			case TrackSource.MICROPHONE: return I.Microphone;
			case TrackSource.SCREEN_SHARE: return I.ScreenShare;
			case TrackSource.SCREEN_SHARE_AUDIO: return I.ScreenShareAudio;
			default: return I.Unknown;
		}
	}
	c.sourceFromProto = V;
	function H(c) {
		switch (c) {
			case StreamState.ACTIVE: return L.Active;
			case StreamState.PAUSED: return L.Paused;
			default: return L.Unknown;
		}
	}
	c.streamStateFromProto = H;
})(Track ||= {});
var separator = "|", ddExtensionURI = "https://aomediacodec.github.io/av1-rtp-spec/#dependency-descriptor-rtp-header-extension";
function unpackStreamId(c) {
	let F = c.split(separator);
	return F.length > 1 ? [F[0], c.substr(F[0].length + 1)] : [c, ""];
}
function sleep(c) {
	return new TypedPromise((F) => CriticalTimers.setTimeout(F, c));
}
function supportsTransceiver() {
	return "addTransceiver" in RTCPeerConnection.prototype;
}
function supportsAddTrack() {
	return "addTrack" in RTCPeerConnection.prototype;
}
function supportsAV1() {
	if (!("getCapabilities" in RTCRtpSender) || isSafari() || isFireFox()) return !1;
	let c = RTCRtpSender.getCapabilities("video"), F = !1;
	if (c) {
		for (let I of c.codecs) if (I.mimeType.toLowerCase() === "video/av1") {
			F = !0;
			break;
		}
	}
	return F;
}
function supportsVP9() {
	if (!("getCapabilities" in RTCRtpSender) || isFireFox()) return !1;
	if (isSafari()) {
		let c = getBrowser();
		if (c?.version && compareVersions(c.version, "16") < 0 || c?.os === "iOS" && c?.osVersion && compareVersions(c.osVersion, "16") < 0) return !1;
	}
	let c = RTCRtpSender.getCapabilities("video"), F = !1;
	if (c) {
		for (let I of c.codecs) if (I.mimeType.toLowerCase() === "video/vp9") {
			F = !0;
			break;
		}
	}
	return F;
}
function isSVCCodec(c) {
	return c === "av1" || c === "vp9";
}
function negotiateDependencyDescriptor(c) {
	let F = c.getHeaderExtensionsToNegotiate?.call(c);
	if (!F || !c.setHeaderExtensionsToNegotiate) return !1;
	let I = F.find((c) => c.uri === ddExtensionURI);
	if (!I) return !1;
	if (I.direction !== "stopped") return !0;
	I.direction = "sendrecv";
	try {
		return c.setHeaderExtensionsToNegotiate(F), !0;
	} catch {
		return !1;
	}
}
function isSVCSimulcast(c, F) {
	return isSVCCodec(c) && !!F?.simulcast && !!F.scalabilityMode?.startsWith("L1T");
}
function usesLegacySVCEncodings() {
	let c = getBrowser();
	return isSafariBased() || isReactNative() || c?.name === "Chrome" && compareVersions(c.version, "113") < 0;
}
var svcSimulcastMinServerVersion = "1.13.6";
function isSVCSimulcastSupportedByServer(c) {
	return c ? compareVersions(c, svcSimulcastMinServerVersion) > 0 : !1;
}
function supportsSetSinkId(c) {
	return !document || isSafariBased() ? !1 : (c ||= document.createElement("audio"), "setSinkId" in c);
}
function isBrowserSupported() {
	return typeof RTCPeerConnection > "u" ? !1 : supportsTransceiver() || supportsAddTrack();
}
function isFireFox() {
	return getBrowser()?.name === "Firefox";
}
function isChromiumBased() {
	let c = getBrowser();
	return !!c && c.name === "Chrome" && c.os !== "iOS";
}
function isScriptTransformSupportedForWorker() {
	return typeof window < "u" && window.RTCRtpScriptTransform !== void 0 && !isChromiumBased();
}
function isSafari() {
	return getBrowser()?.name === "Safari";
}
function isSafariBased() {
	let c = getBrowser();
	return c?.name === "Safari" || c?.os === "iOS";
}
function isIPadOS() {
	if (!isWeb()) return !1;
	let c = getBrowser();
	return c?.name === "Safari" && c?.os === "macOS" && navigator.maxTouchPoints > 1;
}
function isAppleMobile() {
	return getBrowser()?.os === "iOS" || isIPadOS();
}
function isSafari17Based() {
	let c = getBrowser();
	return c?.name === "Safari" && c.version.startsWith("17.") || c?.os === "iOS" && !!c?.osVersion && compareVersions(c.osVersion, "17") >= 0;
}
function isSafariSvcApi(c) {
	return c ||= getBrowser(), c?.name === "Safari" && compareVersions(c.version, "18.3") > 0 || c?.os === "iOS" && !!c?.osVersion && compareVersions(c.osVersion, "18.3") > 0;
}
function isMobile() {
	return isWeb() ? navigator.userAgentData?.mobile ?? /Tablet|iPad|Mobile|Android|BlackBerry/.test(navigator.userAgent) : !1;
}
function isE2EESimulcastSupported() {
	let c = getBrowser(), F = "17.2";
	if (c) return c.name !== "Safari" && c.os !== "iOS" || c.os === "iOS" && c.osVersion && compareVersions(c.osVersion, F) >= 0 ? !0 : c.name === "Safari" && compareVersions(c.version, F) >= 0;
}
function isWeb() {
	return typeof document < "u";
}
function isReactNative() {
	return navigator.product == "ReactNative";
}
function isCloud(c) {
	return c.hostname.endsWith(".livekit.cloud") || c.hostname.endsWith(".livekit.run");
}
function extractProjectFromUrl(c) {
	return isCloud(c) ? c.hostname.split(".")[0] : null;
}
function getLKReactNativeInfo() {
	if (global && global.LiveKitReactNativeGlobal) return global.LiveKitReactNativeGlobal;
}
function getReactNativeOs() {
	if (!isReactNative()) return;
	let c = getLKReactNativeInfo();
	if (c) return c.platform;
}
function getDevicePixelRatio() {
	if (isWeb()) return window.devicePixelRatio;
	if (isReactNative()) {
		let c = getLKReactNativeInfo();
		if (c) return c.devicePixelRatio;
	}
	return 1;
}
function compareVersions(c, F) {
	let I = c.split("."), L = F.split("."), R = Math.min(I.length, L.length);
	for (let c = 0; c < R; ++c) {
		let F = parseInt(I[c], 10), z = parseInt(L[c], 10);
		if (F > z) return 1;
		if (F < z) return -1;
		if (c === R - 1 && F === z) return 0;
	}
	return c === "" && F !== "" ? -1 : F === "" ? 1 : I.length == L.length ? 0 : I.length < L.length ? -1 : 1;
}
function roDispatchCallback(c) {
	for (let F of c) F.target.handleResize(F);
}
function ioDispatchCallback(c) {
	for (let F of c) F.target.handleVisibilityChanged(F);
}
var resizeObserver = null, getResizeObserver = () => (resizeObserver ||= new ResizeObserver(roDispatchCallback), resizeObserver), intersectionObserver = null, getIntersectionObserver = () => (intersectionObserver ||= new IntersectionObserver(ioDispatchCallback, {
	root: null,
	rootMargin: "0px"
}), intersectionObserver);
function getClientInfo(c) {
	let F = new ClientInfo({
		capabilities: c,
		sdk: ClientInfo_SDK.JS,
		protocol: 17,
		clientProtocol: 2,
		version
	});
	return isReactNative() && (F.os = getReactNativeOs() ?? ""), F;
}
function createDummyVideoStreamTrack() {
	let c = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : 16, F = arguments.length > 1 && arguments[1] !== void 0 ? arguments[1] : 16, I = arguments.length > 2 && arguments[2] !== void 0 ? arguments[2] : !1, L = arguments.length > 3 && arguments[3] !== void 0 ? arguments[3] : !1, R = document.createElement("canvas");
	R.width = c, R.height = F;
	let z = R.getContext("2d");
	z?.fillRect(0, 0, R.width, R.height), L && z && (z.beginPath(), z.arc(c / 2, F / 2, 50, 0, Math.PI * 2, !0), z.closePath(), z.fillStyle = "grey", z.fill());
	let B = _slicedToArray(R.captureStream().getTracks(), 1)[0];
	if (!B) throw Error("Could not get empty media stream video track");
	return B.enabled = I, B;
}
var emptyAudioStreamTrack;
function getEmptyAudioStreamTrack() {
	if (!emptyAudioStreamTrack) {
		let c = new AudioContext(), F = c.createOscillator(), I = c.createGain();
		I.gain.setValueAtTime(0, 0);
		let L = c.createMediaStreamDestination();
		if (F.connect(I), I.connect(L), F.start(), emptyAudioStreamTrack = _slicedToArray(L.stream.getAudioTracks(), 1)[0], !emptyAudioStreamTrack) throw Error("Could not get empty media stream audio track");
		emptyAudioStreamTrack.enabled = !1;
	}
	return emptyAudioStreamTrack.clone();
}
var Future = class {
	get isResolved() {
		return this._isResolved;
	}
	constructor(c, F) {
		this._isResolved = !1, this.onFinally = F, this.promise = new Promise((F, I) => __awaiter(this, void 0, void 0, function* () {
			this.resolve = F, this.reject = I, c && (yield c(F, I));
		})).finally(() => {
			var c;
			this._isResolved = !0, (c = this.onFinally) == null || c.call(this);
		});
	}
};
function isVideoCodec(c) {
	return videoCodecs.includes(c);
}
function unwrapConstraint(c) {
	if (typeof c == "string" || typeof c == "number") return c;
	if (Array.isArray(c)) return c[0];
	if (c.exact !== void 0) return Array.isArray(c.exact) ? c.exact[0] : c.exact;
	if (c.ideal !== void 0) return Array.isArray(c.ideal) ? c.ideal[0] : c.ideal;
	throw Error("could not unwrap constraint");
}
function toWebsocketUrl(c) {
	return c.startsWith("http") ? c.replace(/^(http)/, "ws") : c;
}
function toHttpUrl(c) {
	return c.startsWith("ws") ? c.replace(/^(ws)/, "http") : c;
}
function extractTranscriptionSegments(c, F) {
	return c.segments.map((c) => {
		let I = c.id, L = c.text, R = c.language, z = c.startTime, B = c.endTime, V = c.final, H = F.get(I) ?? Date.now(), U = Date.now();
		return V ? F.delete(I) : F.set(I, H), {
			id: I,
			text: L,
			startTime: Number.parseInt(z.toString()),
			endTime: Number.parseInt(B.toString()),
			final: V,
			language: R,
			firstReceivedTime: H,
			lastReceivedTime: U
		};
	});
}
function extractChatMessage(c) {
	let F = c.id, I = c.timestamp, L = c.message, R = c.editTimestamp;
	return {
		id: F,
		timestamp: Number.parseInt(I.toString()),
		editTimestamp: R ? Number.parseInt(R.toString()) : void 0,
		message: L
	};
}
function getDisconnectReasonFromConnectionError(c) {
	switch (c.reason) {
		case ConnectionErrorReason.LeaveRequest: return c.context;
		case ConnectionErrorReason.Cancelled: return DisconnectReason.CLIENT_INITIATED;
		case ConnectionErrorReason.NotAllowed: return DisconnectReason.USER_REJECTED;
		case ConnectionErrorReason.ServerUnreachable: return DisconnectReason.JOIN_FAILURE;
		default: return DisconnectReason.UNKNOWN_REASON;
	}
}
function bigIntToNumber(c) {
	return c === void 0 ? void 0 : Number(c);
}
function numberToBigInt(c) {
	return c === void 0 ? void 0 : BigInt(c);
}
function isLocalTrack(c) {
	return !!c && !(c instanceof MediaStreamTrack) && c.isLocal;
}
function isAudioTrack(c) {
	return !!c && c.kind == Track.Kind.Audio;
}
function isVideoTrack(c) {
	return !!c && c.kind == Track.Kind.Video;
}
function isLocalVideoTrack(c) {
	return isLocalTrack(c) && isVideoTrack(c);
}
function isLocalAudioTrack(c) {
	return isLocalTrack(c) && isAudioTrack(c);
}
function isRemoteTrack(c) {
	return !!c && !c.isLocal;
}
function isRemotePub(c) {
	return !!c && !c.isLocal;
}
function isRemoteVideoTrack(c) {
	return isRemoteTrack(c) && isVideoTrack(c);
}
function isLocalParticipant(c) {
	return c.isLocal;
}
function splitUtf8(c, F) {
	let I = [], L = new TextEncoder().encode(c);
	for (; L.length > F;) {
		let c = F;
		for (; c > 0;) {
			let F = L[c];
			if (F !== void 0 && (F & 192) != 128) break;
			c--;
		}
		I.push(L.slice(0, c)), L = L.slice(c);
	}
	return L.length > 0 && I.push(L), I;
}
function readableFromBytes(c) {
	return new ReadableStream({ start(F) {
		F.enqueue(c), F.close();
	} });
}
function readBytesInChunks(c, F) {
	return __asyncGenerator(this, arguments, function* () {
		let I = c.getReader(), L = new Uint8Array();
		try {
			for (;;) {
				let c = yield __await(I.read()), R = c.done, z = c.value;
				if (R) break;
				if (z.byteLength === 0) continue;
				let B = new Uint8Array(L.byteLength + z.byteLength);
				for (B.set(L), B.set(z, L.byteLength), L = B; L.byteLength >= F;) yield yield __await(L.slice(0, F)), L = L.slice(F);
			}
			L.byteLength > 0 && (yield yield __await(L));
		} finally {
			I.releaseLock();
		}
	});
}
function extractMaxAgeFromRequestHeaders(c) {
	let F = c.get("Cache-Control");
	if (F) {
		let c = F.match(/(?:^|[,\s])max-age=(\d+)/)?.[1];
		if (c) return parseInt(c, 10);
	}
}
function isCompressionStreamSupported() {
	return typeof CompressionStream < "u";
}
var deflateRawCompressionSupported = null;
function isDeflateRawCompressionSupported() {
	return typeof deflateRawCompressionSupported != "boolean" && (deflateRawCompressionSupported = probeDeflateRawCompressionSupport()), deflateRawCompressionSupported;
}
function probeDeflateRawCompressionSupport() {
	if (typeof CompressionStream > "u" || typeof DecompressionStream > "u") return !1;
	try {
		return new CompressionStream("deflate-raw"), new DecompressionStream("deflate-raw"), !0;
	} catch {
		return !1;
	}
}
function isPublisherOfferWithJoinSupported() {
	return isCompressionStreamSupported() && !isFireFox();
}
function extractTrackSid(c, F) {
	let I = _slicedToArray(unpackStreamId(F.id), 2)[1];
	if (I?.startsWith("TR")) return I;
	if (c.id.startsWith("TR")) return c.id;
}
function createRtcUrl(c, F) {
	let I = arguments.length > 2 && arguments[2] !== void 0 ? arguments[2] : !1, L = createV0RtcUrl(c, F);
	return I ? L : appendUrlPath(L, "v1");
}
function createV0RtcUrl(c, F) {
	let I = new URL(toWebsocketUrl(c));
	return F.forEach((c, F) => {
		I.searchParams.set(F, c);
	}), appendUrlPath(I, "rtc");
}
function createValidateUrl(c) {
	return appendUrlPath(new URL(toHttpUrl(c)), "validate");
}
function ensureTrailingSlash(c) {
	return c.endsWith("/") ? c : `${c}/`;
}
function appendUrlPath(c, F) {
	return c.pathname = `${ensureTrailingSlash(c.pathname)}${F}`, c;
}
function parseSignalResponse(c) {
	if (typeof c == "string") return SignalResponse.fromJson(JSON.parse(c), { ignoreUnknownFields: !0 });
	if (c instanceof ArrayBuffer) return SignalResponse.fromBinary(new Uint8Array(c));
	throw Error(`could not decode websocket message: ${typeof c}`);
}
function getAbortReasonAsString(c) {
	let F = arguments.length > 1 && arguments[1] !== void 0 ? arguments[1] : "Unknown reason";
	if (c instanceof Error) return c.message;
	if (!(c instanceof AbortSignal)) return F;
	let I = c.reason;
	switch (typeof I) {
		case "string": return I;
		case "object": return I instanceof Error ? I.message : F;
		default: return "toString" in I ? I.toString() : F;
	}
}
function getErrorDescription(c, F) {
	return c instanceof Error ? c.name && c.message ? `${c.name}: ${c.message}` : c.name : `Encountered unknown ${F} error: ${String(c)}`;
}
var E2EE_FLAG = "lk_e2ee", E2EE_TRACK_ID = "lk_e2ee_track_id", KeyProviderEvent;
(function(c) {
	c.SetKey = "setKey", c.RatchetRequest = "ratchetRequest", c.KeyRatcheted = "keyRatcheted";
})(KeyProviderEvent ||= {});
var KeyHandlerEvent;
(function(c) {
	c.KeyRatcheted = "keyRatcheted";
})(KeyHandlerEvent ||= {});
var EncryptionEvent;
(function(c) {
	c.ParticipantEncryptionStatusChanged = "participantEncryptionStatusChanged", c.EncryptionError = "encryptionError";
})(EncryptionEvent ||= {});
var CryptorEvent;
(function(c) {
	c.Error = "cryptorError";
})(CryptorEvent ||= {});
function isE2EESupported() {
	return isInsertableStreamSupported() || isScriptTransformSupported();
}
function isScriptTransformSupported() {
	return typeof window < "u" && window.RTCRtpScriptTransform !== void 0;
}
function isInsertableStreamSupported() {
	return typeof window < "u" && window.RTCRtpSender !== void 0 && window.RTCRtpSender.prototype.createEncodedStreams !== void 0;
}
function asEncryptablePacket(c) {
	if (c.value?.case !== "sipDtmf" && c.value?.case !== "metrics" && c.value?.case !== "speaker" && c.value?.case !== "transcription" && c.value?.case !== "encryptedPacket") return new EncryptedPacketPayload({ value: c.value });
}
var CryptorErrorReason;
(function(c) {
	c[c.InvalidKey = 0] = "InvalidKey", c[c.MissingKey = 1] = "MissingKey", c[c.InternalError = 2] = "InternalError";
})(CryptorErrorReason ||= {});
var CryptorError = class extends LivekitError {
	constructor(c) {
		let F = arguments.length > 1 && arguments[1] !== void 0 ? arguments[1] : CryptorErrorReason.InternalError, I = arguments.length > 2 ? arguments[2] : void 0;
		super(40, c), this.reason = F, this.participantIdentity = I;
	}
};
function shouldUseFrameMetadataScriptTransform() {
	return isScriptTransformSupportedForWorker();
}
function isFrameMetadataSupported(c) {
	return !!c?.worker && (isInsertableStreamSupported() || shouldUseFrameMetadataScriptTransform());
}
function hasFrameMetadataPublishOptions(c) {
	return !!(c?.timestamp || c?.frameId);
}
function getFrameMetadataFeatures(c) {
	let F = [];
	return c?.timestamp && F.push(PacketTrailerFeature.PTF_USER_TIMESTAMP), c?.frameId && F.push(PacketTrailerFeature.PTF_FRAME_ID), F;
}
function getFrameMetadataPublishOptions(c) {
	if (!c || c.length === 0) return;
	let F = {};
	return c.includes(PacketTrailerFeature.PTF_USER_TIMESTAMP) && (F.timestamp = !0), c.includes(PacketTrailerFeature.PTF_FRAME_ID) && (F.frameId = !0), F.timestamp || F.frameId ? F : void 0;
}
function debounce(c) {
	let F = arguments.length > 1 && arguments[1] !== void 0 ? arguments[1] : 50, I = arguments.length > 2 && arguments[2] !== void 0 ? arguments[2] : {}, L, R = I.isImmediate ?? !1, z = I.callback ?? !1, B = I.maxWait, V = Date.now(), H = [];
	function U() {
		if (B !== void 0) {
			let c = Date.now() - V;
			if (c + F >= B) return B - c;
		}
		return F;
	}
	let W = function() {
		var F = [...arguments];
		let I = this;
		return new Promise((B, W) => {
			let G = function() {
				if (L = void 0, V = Date.now(), !R) {
					let L = c.apply(I, F);
					z && z(L), H.forEach((c) => {
						let F = c.resolve;
						return F(L);
					}), H = [];
				}
			}, K = R && L === void 0;
			if (L !== void 0 && CriticalTimers.clearTimeout(L), L = CriticalTimers.setTimeout(G, U()), K) {
				let L = c.apply(I, F);
				return z && z(L), B(L);
			}
			H.push({
				resolve: B,
				reject: W
			});
		});
	};
	return W.cancel = function(c) {
		L !== void 0 && CriticalTimers.clearTimeout(L), H.forEach((F) => {
			let I = F.reject;
			return I(c);
		}), H = [];
	}, W;
}
var monitorFrequency = 2e3;
function computeBitrate(c, F) {
	if (!F) return 0;
	let I, L;
	return "bytesReceived" in c ? (I = c.bytesReceived, L = F.bytesReceived) : "bytesSent" in c && (I = c.bytesSent, L = F.bytesSent), I === void 0 || L === void 0 || c.timestamp === void 0 || F.timestamp === void 0 ? 0 : (I - L) * 8 * 1e3 / (c.timestamp - F.timestamp);
}
var RemoteTrack = class extends Track {
	constructor(c, F, I, L, R) {
		super(c, I, R), this.timeSyncLoop = () => {
			if (this.listenerCount(TrackEvent.TimeSyncUpdate) === 0) {
				this.timeSyncHandle = void 0;
				return;
			}
			this.timeSyncHandle = requestAnimationFrame(this.timeSyncLoop);
			let c = this.receiver?.getSynchronizationSources()[0];
			if (c) {
				let F = c.timestamp, I = c.rtpTimestamp;
				I && this.rtpTimestamp !== I && (this.emit(TrackEvent.TimeSyncUpdate, {
					timestamp: F,
					rtpTimestamp: I
				}), this.rtpTimestamp = I);
			}
		}, this.onTimeSyncListenerAdded = (c) => {
			c === TrackEvent.TimeSyncUpdate && this.timeSyncHandle === void 0 && (this.timeSyncHandle = requestAnimationFrame(this.timeSyncLoop));
		}, this.sid = F, this.receiver = L;
	}
	get isLocal() {
		return !1;
	}
	setMuted(c) {
		this.isMuted !== c && (this.isMuted = c, this._mediaStreamTrack.enabled = !c, this.emit(c ? TrackEvent.Muted : TrackEvent.Unmuted, this));
	}
	setMediaStream(c) {
		this.mediaStream = c;
		let F = (I) => {
			I.track === this._mediaStreamTrack && (c.removeEventListener("removetrack", F), this.receiver && "playoutDelayHint" in this.receiver && (this.receiver.playoutDelayHint = void 0), this.receiver = void 0, this._currentBitrate = 0, this.emit(TrackEvent.Ended, this));
		};
		c.addEventListener("removetrack", F);
	}
	start() {
		this.startMonitor(), super.enable();
	}
	stop() {
		this.stopMonitor(), super.disable();
	}
	getRTCStatsReport() {
		return __awaiter(this, void 0, void 0, function* () {
			if (this.receiver?.getStats) return yield this.receiver.getStats();
		});
	}
	setPlayoutDelay(c) {
		this.receiver ? "playoutDelayHint" in this.receiver ? this.receiver.playoutDelayHint = c : this.log.warn("Playout delay not supported in this browser") : this.log.warn("Cannot set playout delay, track already ended");
	}
	getPlayoutDelay() {
		if (this.receiver) {
			if ("playoutDelayHint" in this.receiver) return this.receiver.playoutDelayHint;
			this.log.warn("Playout delay not supported in this browser");
		} else this.log.warn("Cannot get playout delay, track already ended");
		return 0;
	}
	startMonitor() {
		this.monitorInterval ||= setInterval(() => this.monitorReceiver(), monitorFrequency), supportsSynchronizationSources() && this.registerTimeSyncUpdate();
	}
	stopMonitor() {
		super.stopMonitor(), this.off("newListener", this.onTimeSyncListenerAdded);
	}
	registerTimeSyncUpdate() {
		let c = this;
		c.off("newListener", this.onTimeSyncListenerAdded), c.on("newListener", this.onTimeSyncListenerAdded), this.timeSyncHandle === void 0 && this.timeSyncLoop();
	}
}, REACTION_DELAY = 100, RemoteVideoTrack = class extends RemoteTrack {
	constructor(c, F, I, L, R) {
		super(c, F, Track.Kind.Video, I, R), this.elementInfos = [], this.monitorReceiver = () => __awaiter(this, void 0, void 0, function* () {
			if (!this.receiver) {
				this._currentBitrate = 0;
				return;
			}
			let c = yield this.getReceiverStats();
			c && this.prevStats && this.receiver && (this._currentBitrate = computeBitrate(c, this.prevStats)), this.prevStats = c;
		}), this.debouncedHandleResize = debounce(() => {
			this.updateDimensions();
		}, REACTION_DELAY), this.adaptiveStreamSettings = L;
	}
	get isAdaptiveStream() {
		return this.adaptiveStreamSettings !== void 0;
	}
	lookupFrameMetadata(c) {
		let F = c.rtpTimestamp;
		return this.frameMetadataExtractor?.lookupMetadata(F);
	}
	setStreamState(c) {
		super.setStreamState(c), this.log.debug("setStreamState", c), this.isAdaptiveStream && c === Track.StreamState.Active && this.updateVisibility();
	}
	get mediaStreamTrack() {
		return this._mediaStreamTrack;
	}
	setMuted(c) {
		super.setMuted(c), this.attachedElements.forEach((F) => {
			c ? detachTrack(this._mediaStreamTrack, F) : attachToElement(this._mediaStreamTrack, F);
		});
	}
	attach(c) {
		if (c ? super.attach(c) : c = super.attach(), this.adaptiveStreamSettings && this.elementInfos.find((F) => F.element === c) === void 0) {
			let F = new HTMLElementInfo(c);
			this.observeElementInfo(F);
		}
		return c;
	}
	observeElementInfo(c) {
		this.adaptiveStreamSettings && this.elementInfos.find((F) => F === c) === void 0 ? (c.handleResize = () => {
			this.debouncedHandleResize();
		}, c.handleVisibilityChanged = () => {
			this.updateVisibility();
		}, this.elementInfos.push(c), c.observe(), this.debouncedHandleResize(), this.updateVisibility()) : this.log.warn("visibility resize observer not triggered", this.logContext);
	}
	stopObservingElementInfo(c) {
		if (!this.isAdaptiveStream) {
			this.log.warn("stopObservingElementInfo ignored", this.logContext);
			return;
		}
		let F = this.elementInfos.filter((F) => F === c);
		for (let c of F) c.stopObserving();
		this.elementInfos = this.elementInfos.filter((F) => F !== c), this.updateVisibility(), this.debouncedHandleResize();
	}
	detach(c) {
		if (c) return this.stopObservingElement(c), super.detach(c);
		let F = super.detach();
		for (let c of F) this.stopObservingElement(c);
		return F;
	}
	getDecoderImplementation() {
		return this.prevStats?.decoderImplementation;
	}
	getReceiverStats() {
		return __awaiter(this, void 0, void 0, function* () {
			if (!this.receiver || !this.receiver.getStats) return;
			let c = yield this.receiver.getStats(), F, I = "", L = /* @__PURE__ */ new Map();
			return c.forEach((c) => {
				c.type === "inbound-rtp" ? (I = c.codecId, F = {
					type: "video",
					streamId: c.id,
					framesDecoded: c.framesDecoded,
					framesDropped: c.framesDropped,
					framesReceived: c.framesReceived,
					packetsReceived: c.packetsReceived,
					packetsLost: c.packetsLost,
					frameWidth: c.frameWidth,
					frameHeight: c.frameHeight,
					pliCount: c.pliCount,
					firCount: c.firCount,
					nackCount: c.nackCount,
					jitter: c.jitter,
					timestamp: c.timestamp,
					bytesReceived: c.bytesReceived,
					decoderImplementation: c.decoderImplementation
				}) : c.type === "codec" && L.set(c.id, c);
			}), F && I !== "" && L.get(I) && (F.mimeType = L.get(I).mimeType), F;
		});
	}
	stopObservingElement(c) {
		let F = this.elementInfos.filter((F) => F.element === c);
		for (let c of F) this.stopObservingElementInfo(c);
	}
	handleAppVisibilityChanged() {
		let c = Object.create(null, { handleAppVisibilityChanged: { get: () => super.handleAppVisibilityChanged } });
		return __awaiter(this, void 0, void 0, function* () {
			yield c.handleAppVisibilityChanged.call(this), this.isAdaptiveStream && this.updateVisibility();
		});
	}
	updateVisibility(c) {
		let F = this.elementInfos.reduce((c, F) => Math.max(c, F.visibilityChangedAt || 0), 0), I = this.adaptiveStreamSettings?.pauseVideoInBackground ?? !0 ? this.isInBackground : !1, L = this.elementInfos.some((c) => c.pictureInPicture), R = this.elementInfos.some((c) => c.visible) && !I || L;
		if (!(this.lastVisible === R && !c)) {
			if (!R && Date.now() - F < REACTION_DELAY) {
				CriticalTimers.setTimeout(() => {
					this.updateVisibility();
				}, REACTION_DELAY);
				return;
			}
			this.lastVisible = R, this.emit(TrackEvent.VisibilityChanged, R, this);
		}
	}
	updateDimensions() {
		let c = 0, F = 0, I = this.getPixelDensity();
		for (let L of this.elementInfos) {
			let R = L.width() * I, z = L.height() * I;
			R + z > c + F && (c = R, F = z);
		}
		this.lastDimensions?.width === c && this.lastDimensions?.height === F || (this.lastDimensions = {
			width: c,
			height: F
		}, this.emit(TrackEvent.VideoDimensionsChanged, this.lastDimensions, this));
	}
	getPixelDensity() {
		let c = this.adaptiveStreamSettings?.pixelDensity;
		return c === "screen" ? getDevicePixelRatio() : c || (getDevicePixelRatio() > 2 ? 2 : 1);
	}
}, HTMLElementInfo = class {
	get visible() {
		return this.isPiP || this.isIntersecting;
	}
	get pictureInPicture() {
		return this.isPiP;
	}
	constructor(c, F) {
		this.onVisibilityChanged = (c) => {
			var F;
			let I = c.target, L = c.isIntersecting;
			I === this.element && (this.isIntersecting = L, this.isPiP = isElementInPiP(this.element), this.visibilityChangedAt = Date.now(), (F = this.handleVisibilityChanged) == null || F.call(this));
		}, this.onEnterPiP = () => {
			var c;
			(c = window.documentPictureInPicture?.window) == null || c.addEventListener("pagehide", this.onLeavePiP), queueMicrotask(() => {
				requestAnimationFrame(() => {
					var c;
					this.isPiP = isElementInPiP(this.element), (c = this.handleVisibilityChanged) == null || c.call(this);
				});
			});
		}, this.onLeavePiP = () => {
			var c;
			this.isPiP = isElementInPiP(this.element), (c = this.handleVisibilityChanged) == null || c.call(this);
		}, this.element = c, this.isIntersecting = F ?? isElementInViewport(c), this.isPiP = isWeb() && isElementInPiP(c), this.visibilityChangedAt = 0;
	}
	width() {
		return this.element.clientWidth;
	}
	height() {
		return this.element.clientHeight;
	}
	observe() {
		var c, F;
		this.isIntersecting = isElementInViewport(this.element), this.isPiP = isElementInPiP(this.element), this.element.handleResize = () => {
			var c;
			(c = this.handleResize) == null || c.call(this);
		}, this.element.handleVisibilityChanged = this.onVisibilityChanged, getIntersectionObserver().observe(this.element), getResizeObserver().observe(this.element), this.element.addEventListener("enterpictureinpicture", this.onEnterPiP), this.element.addEventListener("leavepictureinpicture", this.onLeavePiP), (c = window.documentPictureInPicture) == null || c.addEventListener("enter", this.onEnterPiP), (F = window.documentPictureInPicture?.window) == null || F.addEventListener("pagehide", this.onLeavePiP);
	}
	stopObserving() {
		var c, F, I, L;
		(c = getIntersectionObserver()) == null || c.unobserve(this.element), (F = getResizeObserver()) == null || F.unobserve(this.element), this.element.removeEventListener("enterpictureinpicture", this.onEnterPiP), this.element.removeEventListener("leavepictureinpicture", this.onLeavePiP), (I = window.documentPictureInPicture) == null || I.removeEventListener("enter", this.onEnterPiP), (L = window.documentPictureInPicture?.window) == null || L.removeEventListener("pagehide", this.onLeavePiP);
	}
};
function isElementInPiP(c) {
	if (document.pictureInPictureElement === c) return !0;
	let F = window.documentPictureInPicture?.window;
	return F ? isDocumentInPiPWindow(c.ownerDocument, F) && isElementInViewport(c, F) : !1;
}
function isDocumentInPiPWindow(c, F) {
	if (c.defaultView?.top === F) return !0;
	let I = c;
	for (; I;) {
		if (I === F.document) return !0;
		try {
			I = I.defaultView?.frameElement?.ownerDocument;
		} catch {
			return !1;
		}
	}
	return !1;
}
function isElementInViewport(c, F) {
	let I = F || window, L = c.offsetTop, R = c.offsetLeft, z = c.offsetWidth, B = c.offsetHeight, V = c.hidden, H = getComputedStyle(c).display;
	for (; c.offsetParent;) c = c.offsetParent, L += c.offsetTop, R += c.offsetLeft;
	return L < I.pageYOffset + I.innerHeight && R < I.pageXOffset + I.innerWidth && L + B > I.pageYOffset && R + z > I.pageXOffset && !V && H !== "none";
}
var E2EEManager = class c extends eventsExports.EventEmitter {
	get logContext() {
		return {
			room: this.room?.name,
			participant: this.room?.localParticipant.identity
		};
	}
	constructor(c, F) {
		super(), this.decryptDataRequests = /* @__PURE__ */ new Map(), this.encryptDataRequests = /* @__PURE__ */ new Map(), this.log = getLogger(LoggerNames.E2EE, () => this.logContext), this.onWorkerMessage = (c) => {
			let F = c.data, I = F.kind, L = F.data;
			switch (I) {
				case "error":
					if (L.uuid) {
						let c = this.decryptDataRequests.get(L.uuid);
						if (c?.reject) {
							c.reject(L.error);
							break;
						}
						let F = this.encryptDataRequests.get(L.uuid);
						if (F?.reject) {
							F.reject(L.error);
							break;
						}
					}
					this.log.error(L.error.message), this.emit(EncryptionEvent.EncryptionError, L.error, L.participantIdentity);
					break;
				case "initAck":
					L.enabled && this.keyProvider.getKeys().forEach((c) => {
						this.postKey(c, !1);
					});
					break;
				case "enable":
					if (L.enabled && this.keyProvider.getKeys().forEach((c) => {
						this.postKey(c, !1);
					}), this.encryptionEnabled !== L.enabled && L.participantIdentity === this.room?.localParticipant.identity) this.emit(EncryptionEvent.ParticipantEncryptionStatusChanged, L.enabled, this.room.localParticipant), this.encryptionEnabled = L.enabled;
					else if (L.participantIdentity) {
						let c = this.room?.getParticipantByIdentity(L.participantIdentity);
						if (!c) throw TypeError(`couldn't set encryption status, participant not found${L.participantIdentity}`);
						this.emit(EncryptionEvent.ParticipantEncryptionStatusChanged, L.enabled, c);
					}
					break;
				case "ratchetKey":
					this.keyProvider.emit(KeyProviderEvent.KeyRatcheted, L.ratchetResult, L.participantIdentity, L.keyIndex);
					break;
				case "decryptDataResponse":
					let c = this.decryptDataRequests.get(L.uuid);
					c?.resolve && c.resolve(L);
					break;
				case "encryptDataResponse":
					let F = this.encryptDataRequests.get(L.uuid);
					F?.resolve && F.resolve(L);
					break;
				case "packetTrailerMetadata":
					this.handleFrameMetadata(L.trackId, L.rtpTimestamp, L.ssrc, L.metadata);
					break;
				case "log":
					workerLogger[L.level](L.msg, L.context);
					break;
			}
		}, this.onWorkerError = (c) => {
			this.log.error("e2ee worker encountered an error:", { error: c.error }), this.emit(EncryptionEvent.EncryptionError, c.error, void 0);
		}, this.keyProvider = c.keyProvider, this.worker = c.worker, this.encryptionEnabled = !1, this.dataChannelEncryptionEnabled = F;
	}
	get isEnabled() {
		return this.encryptionEnabled;
	}
	get isDataChannelEncryptionEnabled() {
		return this.isEnabled && this.dataChannelEncryptionEnabled;
	}
	setup(c) {
		if (!isE2EESupported()) throw new DeviceUnsupportedError("tried to setup end-to-end encryption on an unsupported browser");
		if (this.log.info("setting up e2ee"), c !== this.room) {
			this.room = c, this.setupEventListeners(c, this.keyProvider);
			let F = {
				kind: "init",
				data: {
					keyProviderOptions: this.keyProvider.getOptions(),
					loglevel: workerLogger.getLevel()
				}
			};
			this.worker && (this.log.info("initializing worker", { worker: this.worker }), this.worker.onmessage = this.onWorkerMessage, this.worker.onerror = this.onWorkerError, this.worker.postMessage(F), this.subscribeToLogLevelChanges());
		}
	}
	subscribeToLogLevelChanges() {
		var F;
		(F = this.unsubscribeLogLevel) == null || F.call(this);
		let I;
		if (c.disposeRegistry) {
			let F = new WeakRef(this.worker);
			I = onWorkerLogLevelChanged((c) => {
				let L = F.deref();
				if (!L) {
					I?.();
					return;
				}
				L.postMessage({
					kind: "setLogLevel",
					data: { level: c }
				});
			}), c.disposeRegistry.register(this, I, this);
		} else {
			let c = this.worker;
			I = onWorkerLogLevelChanged((F) => {
				c.postMessage({
					kind: "setLogLevel",
					data: { level: F }
				});
			});
		}
		this.unsubscribeLogLevel = I;
	}
	dispose() {
		var F, I, L;
		(F = this.unsubscribeLogLevel) == null || F.call(this), this.unsubscribeLogLevel = void 0, c.disposeRegistry && c.disposeRegistry.unregister(this);
		let R = new CryptorError("E2EEManager disposed", CryptorErrorReason.InternalError);
		for (let c of [...this.encryptDataRequests.values()]) (I = c.reject) == null || I.call(c, R);
		for (let c of [...this.decryptDataRequests.values()]) (L = c.reject) == null || L.call(c, R);
		this.worker && (this.worker.onmessage = null, this.worker.onerror = null), this.removeAllListeners();
	}
	setParticipantCryptorEnabled(c, F) {
		this.log.debug(`set e2ee to ${c} for participant ${F}`), this.postEnable(c, F);
	}
	setSifTrailer(c) {
		!c || c.length === 0 ? this.log.warn("ignoring server sent trailer as it's empty") : this.postSifTrailer(c);
	}
	handleFrameMetadata(c, F, I, L) {
		if (this.room) {
			for (let R of [this.room.localParticipant, ...this.room.remoteParticipants.values()]) for (let z of R.trackPublications.values()) if (z.track && z.track.mediaStreamID === c && z.track instanceof RemoteVideoTrack && z.track.frameMetadataExtractor) {
				z.track.frameMetadataExtractor.storeMetadata(F, I, L);
				return;
			}
		}
	}
	setupEngine(c) {
		c.on(EngineEvent.RTPVideoMapUpdate, (c) => {
			this.postRTPMap(c);
		});
	}
	setupEventListeners(c, F) {
		c.on(RoomEvent.TrackPublished, (c, F) => this.setParticipantCryptorEnabledForPublication(c, F.identity)), c.on(RoomEvent.ConnectionStateChanged, (F) => {
			F === ConnectionState.Connected && c.remoteParticipants.forEach((c) => {
				c.trackPublications.forEach((F) => {
					this.setParticipantCryptorEnabledForPublication(F, c.identity);
				});
			});
		}).on(RoomEvent.TrackUnsubscribed, (c, F, I) => {
			var L;
			let R = {
				kind: "removeTransform",
				data: {
					participantIdentity: I.identity,
					trackId: c.mediaStreamID
				}
			};
			(L = this.worker) == null || L.postMessage(R);
		}).on(RoomEvent.TrackSubscribed, (c, F, I) => {
			this.setupE2EEReceiver(c, I.identity, F.trackInfo);
		}).on(RoomEvent.SignalConnected, () => {
			if (!this.room) throw TypeError("expected room to be present on signal connect");
			let c = F.getLatestManuallySetKeyIndex();
			F.getKeys().forEach((F) => {
				this.postKey(F, c === (F.keyIndex ?? 0));
			}), this.setParticipantCryptorEnabled(this.room.localParticipant.isE2EEEnabled, this.room.localParticipant.identity);
		}), c.localParticipant.on(ParticipantEvent.LocalSenderCreated, (c, F) => __awaiter(this, void 0, void 0, function* () {
			this.setupE2EESender(F, c);
		})), c.localParticipant.on(ParticipantEvent.LocalTrackPublished, (c) => {
			if (!isVideoTrack(c.track) || !isSafariBased()) return;
			let F = {
				kind: "updateCodec",
				data: {
					trackId: c.track.mediaStreamID,
					codec: mimeTypeToVideoCodecString(c.trackInfo.codecs[0].mimeType),
					participantIdentity: this.room.localParticipant.identity,
					hasPacketTrailer: !1
				}
			};
			this.worker.postMessage(F);
		}), F.on(KeyProviderEvent.SetKey, (c, F) => this.postKey(c, F ?? !0)).on(KeyProviderEvent.RatchetRequest, (c, F) => this.postRatchetRequest(c, F));
	}
	encryptData(c) {
		return __awaiter(this, void 0, void 0, function* () {
			if (!this.worker) throw Error("could not encrypt data, worker is missing");
			let F = crypto.randomUUID(), I = {
				kind: "encryptDataRequest",
				data: {
					uuid: F,
					payload: c,
					participantIdentity: this.room.localParticipant.identity
				}
			}, L = new Future();
			return L.onFinally = () => {
				this.encryptDataRequests.delete(F);
			}, this.encryptDataRequests.set(F, L), this.worker.postMessage(I), L.promise;
		});
	}
	handleEncryptedData(c, F, I, L) {
		if (!this.worker) throw Error("could not handle encrypted data, worker is missing");
		let R = crypto.randomUUID(), z = {
			kind: "decryptDataRequest",
			data: {
				uuid: R,
				payload: c,
				iv: F,
				participantIdentity: I,
				keyIndex: L
			}
		}, B = new Future();
		return B.onFinally = () => {
			this.decryptDataRequests.delete(R);
		}, this.decryptDataRequests.set(R, B), this.worker.postMessage(z), B.promise;
	}
	postRatchetRequest(c, F) {
		if (!this.worker) throw Error("could not ratchet key, worker is missing");
		let I = {
			kind: "ratchetRequest",
			data: {
				participantIdentity: c,
				keyIndex: F
			}
		};
		this.worker.postMessage(I);
	}
	postKey(c, F) {
		let I = c.key, L = c.participantIdentity, R = c.keyIndex;
		if (!this.worker) throw Error("could not set key, worker is missing");
		let z = {
			kind: "setKey",
			data: {
				participantIdentity: L,
				isPublisher: L === this.room?.localParticipant.identity,
				key: I,
				keyIndex: R,
				updateCurrentKeyIndex: F
			}
		};
		this.worker.postMessage(z);
	}
	postEnable(c, F) {
		if (this.worker) {
			let I = {
				kind: "enable",
				data: {
					enabled: c,
					participantIdentity: F
				}
			};
			this.worker.postMessage(I);
		} else throw ReferenceError("failed to enable e2ee, worker is not ready");
	}
	postRTPMap(c) {
		if (!this.worker) throw TypeError("could not post rtp map, worker is missing");
		if (!this.room?.localParticipant.identity) throw TypeError("could not post rtp map, local participant identity is missing");
		let F = {
			kind: "setRTPMap",
			data: {
				map: c,
				participantIdentity: this.room.localParticipant.identity
			}
		};
		this.worker.postMessage(F);
	}
	postSifTrailer(c) {
		if (!this.worker) throw Error("could not post SIF trailer, worker is missing");
		let F = {
			kind: "setSifTrailer",
			data: { trailer: c }
		};
		this.worker.postMessage(F);
	}
	setParticipantCryptorEnabledForPublication(c, F) {
		if (!c.trackInfo) {
			this.log.warn("skipping e2ee enabled update for publication without trackInfo", { trackSid: c.trackSid });
			return;
		}
		this.setParticipantCryptorEnabled(c.trackInfo.encryption !== Encryption_Type.NONE, F);
	}
	setupE2EEReceiver(c, F, I) {
		if (!c.receiver) return;
		if (!I?.mimeType || I.mimeType === "") throw TypeError("MimeType missing from trackInfo, cannot set up E2EE cryptor");
		let L = c.kind === "video" && !!I.packetTrailerFeatures && I.packetTrailerFeatures.length > 0;
		this.handleReceiver(c.receiver, c.mediaStreamID, F, c.kind === "video" ? mimeTypeToVideoCodecString(I.mimeType) : void 0, L);
	}
	setupE2EESender(c, F) {
		if (!isLocalTrack(c) || !F) {
			F || this.log.warn("early return because sender is not ready");
			return;
		}
		this.handleSender(F, c.mediaStreamID, void 0, isVideoTrack(c) ? c.publishOptions?.frameMetadata ?? c.publishOptions?.packetTrailer : void 0);
	}
	handleReceiver(c, F, I, L, R) {
		return __awaiter(this, void 0, void 0, function* () {
			if (this.worker) {
				if (isScriptTransformSupportedForWorker()) {
					let z = {
						kind: "decode",
						participantIdentity: I,
						trackId: F,
						codec: L,
						hasPacketTrailer: R
					};
					c.transform = new RTCRtpScriptTransform(this.worker, z);
				} else {
					if (E2EE_FLAG in c && E2EE_TRACK_ID in c) {
						let z = {
							kind: "updateCodec",
							data: {
								trackId: F,
								previousTrackId: c[E2EE_TRACK_ID],
								codec: L,
								participantIdentity: I,
								hasPacketTrailer: R
							}
						};
						this.worker.postMessage(z), c[E2EE_TRACK_ID] = F;
						return;
					}
					let z = c.writableStream, B = c.readableStream;
					if (!z || !B) {
						let F = c.createEncodedStreams();
						c.writableStream = F.writable, z = F.writable, c.readableStream = F.readable, B = F.readable;
					}
					let V = {
						kind: "decode",
						data: {
							readableStream: B,
							writableStream: z,
							trackId: F,
							codec: L,
							participantIdentity: I,
							hasPacketTrailer: R
						}
					};
					this.worker.postMessage(V, [B, z]);
				}
				c[E2EE_FLAG] = !0, c[E2EE_TRACK_ID] = F;
			}
		});
	}
	handleSender(c, F, I, L) {
		if (!(E2EE_FLAG in c || !this.worker)) {
			if (!this.room?.localParticipant.identity || this.room.localParticipant.identity === "") throw TypeError("local identity needs to be known in order to set up encrypted sender");
			if (isScriptTransformSupportedForWorker()) {
				this.log.info("initialize script transform");
				let R = {
					kind: "encode",
					participantIdentity: this.room.localParticipant.identity,
					trackId: F,
					codec: I,
					hasPacketTrailer: hasFrameMetadataPublishOptions(L),
					packetTrailer: L
				};
				c.transform = new RTCRtpScriptTransform(this.worker, R);
			} else {
				this.log.info("initialize encoded streams");
				let R = c.createEncodedStreams(), z = {
					kind: "encode",
					data: {
						readableStream: R.readable,
						writableStream: R.writable,
						codec: I,
						trackId: F,
						participantIdentity: this.room.localParticipant.identity,
						hasPacketTrailer: hasFrameMetadataPublishOptions(L),
						packetTrailer: L
					}
				};
				this.worker.postMessage(z, [R.readable, R.writable]);
			}
			c[E2EE_FLAG] = !0;
		}
	}
};
E2EEManager.disposeRegistry = typeof FinalizationRegistry < "u" && typeof WeakRef < "u" && new FinalizationRegistry((c) => {
	c();
});
var MAX_ENTRIES = 300, FrameMetadataExtractor = class {
	constructor() {
		this.metadataMap = /* @__PURE__ */ new Map(), this.activeSsrc = 0;
	}
	storeMetadata(c, F, I) {
		for (this.activeSsrc !== 0 && this.activeSsrc !== F && this.metadataMap.clear(), this.activeSsrc = F; this.metadataMap.size >= MAX_ENTRIES;) {
			let c = this.metadataMap.keys().next().value;
			this.metadataMap.delete(c);
		}
		this.metadataMap.set(c, I);
	}
	lookupMetadata(c) {
		return this.metadataMap.get(c);
	}
	dispose() {
		this.metadataMap.clear(), this.activeSsrc = 0;
	}
}, FrameMetadataManager = class {
	constructor(c) {
		this.extractors = /* @__PURE__ */ new Map(), this.workerPipelines = /* @__PURE__ */ new Map(), this.onWorkerMessage = (c) => {
			let F = c.data;
			if (F.kind === "metadata") {
				let c = this.extractors.get(F.data.trackId);
				c && c.storeMetadata(F.data.rtpTimestamp, F.data.ssrc, F.data.metadata);
			}
		}, this.onWorkerError = (c) => {
			livekitLogger.error("frame metadata worker encountered an error:", { error: c.error });
		}, this.worker = c?.worker;
	}
	setup(c) {
		c !== this.room && (this.room = c, this.worker && (this.worker.onmessage = this.onWorkerMessage, this.worker.onerror = this.onWorkerError, this.worker.postMessage({ kind: "init" })), c.on(RoomEvent.TrackSubscribed, (c, F, I) => {
			c.kind === "video" && this.setupReceiver(c, F.trackInfo);
		}).on(RoomEvent.TrackUnsubscribed, (c) => {
			this.teardownTrack(c);
		}).on(RoomEvent.Disconnected, () => {
			this.cleanup();
		}));
	}
	setupReceiver(c, F) {
		let I = c.receiver;
		if (!I) return;
		if (!(F?.packetTrailerFeatures && F.packetTrailerFeatures.length > 0)) {
			this.room?.hasE2EESetup || this.setupPassthroughReceiver(I, c.mediaStreamID);
			return;
		}
		if (!isFrameMetadataSupported(this.worker ? { worker: this.worker } : void 0) && !this.room?.hasE2EESetup) {
			livekitLogger.warn("frame metadata transform not supported; skipping extraction");
			return;
		}
		let L = new FrameMetadataExtractor(), R = c.mediaStreamID;
		this.extractors.set(R, L), c.frameMetadataExtractor = L, !this.room?.hasE2EESetup && this.setupWorkerReceiver(I, R, !0);
	}
	setupPassthroughReceiver(c, F) {
		if (shouldUseFrameMetadataScriptTransform()) {
			"transform" in c && (c.transform = null);
			return;
		}
		if (this.worker && isFrameMetadataSupported({ worker: this.worker }) && !this.workerPipelines.has(c)) {
			this.setupWorkerReceiver(c, F, !1);
			return;
		}
		this.worker && this.workerPipelines.has(c) && this.setupWorkerReceiver(c, F, !1);
	}
	setupWorkerReceiver(c, F) {
		let I = arguments.length > 2 && arguments[2] !== void 0 ? arguments[2] : !0, L = this.worker;
		if (!L) return;
		if (shouldUseFrameMetadataScriptTransform()) {
			c.transform = new RTCRtpScriptTransform(L, {
				kind: "decode",
				trackId: F
			});
			return;
		}
		let R = this.workerPipelines.get(c);
		if (R) {
			let z = {
				kind: "updateTrackId",
				data: {
					oldTrackId: R,
					newTrackId: F,
					hasPacketTrailer: I
				}
			};
			L.postMessage(z), this.workerPipelines.set(c, F);
			return;
		}
		if (!("createEncodedStreams" in c)) {
			livekitLogger.warn("createEncodedStreams not supported");
			return;
		}
		let z;
		try {
			z = c.createEncodedStreams();
		} catch (c) {
			livekitLogger.warn("failed to create encoded streams", { error: c });
			return;
		}
		let B = {
			kind: "decode",
			data: {
				readableStream: z.readable,
				writableStream: z.writable,
				trackId: F,
				hasPacketTrailer: I
			}
		};
		L.postMessage(B, [z.readable, z.writable]), this.workerPipelines.set(c, F);
	}
	teardownTrack(c) {
		let F = c.mediaStreamID, I = this.extractors.get(F);
		I && (I.dispose(), this.extractors.delete(F)), c instanceof RemoteVideoTrack && (c.frameMetadataExtractor = void 0);
	}
	cleanup() {
		var c;
		for (let c of this.extractors.values()) c.dispose();
		this.extractors.clear(), this.workerPipelines.clear(), (c = this.worker) == null || c.terminate();
	}
}, CONNECTION_BACKOFF_MIN_MS = 500, CONNECTION_BACKOFF_MAX_MS = 15e3, BackOffStrategy = class c {
	constructor() {
		this.failedConnectionAttempts = /* @__PURE__ */ new Map(), this.backOffPromises = /* @__PURE__ */ new Map();
	}
	static getInstance() {
		return this._instance ||= new c(), this._instance;
	}
	addFailedConnectionAttempt(c) {
		let F = extractProjectFromUrl(new URL(c));
		if (!F) return;
		let I = this.failedConnectionAttempts.get(F) ?? 0;
		this.failedConnectionAttempts.set(F, I + 1), this.backOffPromises.set(F, sleep(Math.min(CONNECTION_BACKOFF_MIN_MS * 2 ** I, CONNECTION_BACKOFF_MAX_MS)));
	}
	getBackOffPromise(c) {
		let F = new URL(c), I = F && extractProjectFromUrl(F);
		return I && this.backOffPromises.get(I) || Promise.resolve();
	}
	resetFailedConnectionAttempts(c) {
		let F = new URL(c), I = F && extractProjectFromUrl(F);
		I && (this.failedConnectionAttempts.set(I, 0), this.backOffPromises.set(I, Promise.resolve()));
	}
	resetAll() {
		this.backOffPromises.clear(), this.failedConnectionAttempts.clear();
	}
};
BackOffStrategy._instance = null;
var defaultId = "default", DeviceManager = class c {
	constructor() {
		this._previousDevices = [];
	}
	static getInstance() {
		return this.instance === void 0 && (this.instance = new c()), this.instance;
	}
	get previousDevices() {
		return this._previousDevices;
	}
	getDevices(F) {
		return __awaiter(this, arguments, void 0, function(F) {
			var I = this;
			let L = arguments.length > 1 && arguments[1] !== void 0 ? arguments[1] : !0;
			return function* () {
				if (c.userMediaPromiseMap?.size > 0) {
					livekitLogger.debug("awaiting getUserMedia promise");
					try {
						F ? yield c.userMediaPromiseMap.get(F) : yield Promise.all(c.userMediaPromiseMap.values());
					} catch {
						livekitLogger.warn("error waiting for media permissons");
					}
				}
				let R = yield navigator.mediaDevices.enumerateDevices();
				if (L && !(isSafari() && I.hasDeviceInUse(F)) && (R.filter((c) => c.kind === F).length === 0 || R.some((c) => {
					let I = c.label === "", L = F ? c.kind === F : !0;
					return I && L;
				}))) {
					let c = {
						video: F !== "audioinput" && F !== "audiooutput",
						audio: F !== "videoinput" && { deviceId: { ideal: "default" } }
					}, I = yield navigator.mediaDevices.getUserMedia(c);
					R = yield navigator.mediaDevices.enumerateDevices(), I.getTracks().forEach((c) => {
						c.stop();
					});
				}
				return I._previousDevices = R, F && (R = R.filter((c) => c.kind === F)), R;
			}();
		});
	}
	normalizeDeviceId(c, F, I) {
		return __awaiter(this, void 0, void 0, function* () {
			if (F !== defaultId) return F;
			let L = yield this.getDevices(c), R = L.find((c) => c.deviceId === defaultId);
			if (!R) {
				livekitLogger.warn("could not reliably determine default device");
				return;
			}
			let z = L.find((c) => c.deviceId !== defaultId && c.groupId === (I ?? R.groupId));
			if (!z) {
				livekitLogger.warn("could not reliably determine default device");
				return;
			}
			return z?.deviceId;
		});
	}
	hasDeviceInUse(F) {
		return F ? c.userMediaPromiseMap.has(F) : c.userMediaPromiseMap.size > 0;
	}
};
DeviceManager.mediaDeviceKinds = [
	"audioinput",
	"audiooutput",
	"videoinput"
], DeviceManager.userMediaPromiseMap = /* @__PURE__ */ new Map();
var U16_MAX_SIZE = 65535, U32_MAX_SIZE = 4294967295, WrapAroundUnsignedInt = class c {
	static u16(F) {
		return new c(F, U16_MAX_SIZE);
	}
	static u32(F) {
		return new c(F, U32_MAX_SIZE);
	}
	constructor(c, F) {
		if (this.value = c, c < 0) throw Error("WrapAroundUnsignedInt: cannot faithfully represent an integer smaller than 0");
		if (F > 2 ** 53 - 1) throw Error("WrapAroundUnsignedInt: cannot faithfully represent an integer bigger than MAX_SAFE_INTEGER.");
		this.maxSize = F, this.clamp();
	}
	clamp() {
		for (; this.value > this.maxSize;) this.value -= this.maxSize + 1;
		for (; this.value < 0;) this.value += this.maxSize + 1;
	}
	clone() {
		return new c(this.value, this.maxSize);
	}
	update(c) {
		this.value = c(this.value), this.clamp();
	}
	increment() {
		let c = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : 1;
		this.update((F) => F + c);
	}
	decrement() {
		let c = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : 1;
		this.update((F) => F - c);
	}
	getThenIncrement() {
		let F = this.value;
		return this.increment(), new c(F, this.maxSize);
	}
	isBefore(c) {
		let F = this.value >>> 0, I = (c.value >>> 0) - F >>> 0;
		return I !== 0 && I < this.maxSize + 1;
	}
}, DataTrackTimestamp = class c {
	static fromRtpTicks(F) {
		return new c(F, 9e4);
	}
	static rtpRandom() {
		let F = Math.round(Math.random() * U32_MAX_SIZE);
		return c.fromRtpTicks(F);
	}
	constructor(c, F) {
		this.timestamp = WrapAroundUnsignedInt.u32(c), this.rateInHz = F;
	}
	asTicks() {
		return this.timestamp.value;
	}
	clone() {
		return new c(this.timestamp.value, this.rateInHz);
	}
	wrappingAdd(c) {
		this.timestamp.increment(c);
	}
	isBefore(c) {
		return this.timestamp.isBefore(c.timestamp);
	}
}, DataTrackClock = class c {
	constructor(c, F, I) {
		this.epoch = F, this.base = I, this.previous = I.clone(), this.rateInHz = c;
	}
	static startingNow(F, I) {
		return new c(I, /* @__PURE__ */ new Date(), F);
	}
	static startingAtTime(F, I, L) {
		return new c(L, F, I);
	}
	static rtpStartingNow(F) {
		return c.startingNow(F, 9e4);
	}
	static rtpStartingAtTime(F, I) {
		return c.startingAtTime(F, I, 9e4);
	}
	now() {
		return this.at(/* @__PURE__ */ new Date());
	}
	at(F) {
		let I = F.getTime() - this.epoch.getTime(), L = c.durationInMsToTicks(I, this.rateInHz), R = this.base.clone();
		return R.wrappingAdd(L), R.isBefore(this.previous) && (R = this.previous), this.previous = R.clone(), R.clone();
	}
	static durationInMsToTicks(c, F) {
		let I = (c * 1e6 * F + 5e8) / 1e9;
		return Math.round(I);
	}
};
function coerceToDataView(c) {
	if (c instanceof DataView) return c;
	if (c instanceof ArrayBuffer) return new DataView(c);
	if (c instanceof Uint8Array) return new DataView(c.buffer, c.byteOffset, c.byteLength);
	throw Error(`Error coercing ${c} to DataView - input was not DataView, ArrayBuffer, or Uint8Array.`);
}
var DataTrackHandleErrorReason;
(function(c) {
	c[c.Reserved = 0] = "Reserved", c[c.TooLarge = 1] = "TooLarge";
})(DataTrackHandleErrorReason ||= {});
var DataTrackHandleError = class c extends LivekitReasonedError {
	constructor(c, F) {
		super(19, c), this.name = "DataTrackHandleError", this.reason = F, this.reasonName = DataTrackHandleErrorReason[F];
	}
	isReason(c) {
		return this.reason === c;
	}
	static tooLarge() {
		return new c("Value too large to be a valid track handle", DataTrackHandleErrorReason.TooLarge);
	}
	static reserved(F) {
		return new c(`0x${F.toString(16)} is a reserved value.`, DataTrackHandleErrorReason.Reserved);
	}
}, DataTrackHandle = { fromNumber(c) {
	if (c === 0) throw DataTrackHandleError.reserved(c);
	if (c > U16_MAX_SIZE) throw DataTrackHandleError.tooLarge();
	return c;
} }, DataTrackHandleAllocator = class {
	constructor() {
		this.value = 0;
	}
	get() {
		return this.value += 1, this.value > U16_MAX_SIZE ? null : this.value;
	}
	reset() {
		this.value = 0;
	}
}, DataTrackInfo = {
	from(c) {
		return {
			sid: c.sid,
			pubHandle: c.pubHandle,
			name: c.name,
			usesE2ee: c.encryption !== Encryption_Type.NONE
		};
	},
	toProtobuf(c) {
		return new DataTrackInfo$1({
			sid: c.sid,
			pubHandle: c.pubHandle,
			name: c.name,
			encryption: c.usesE2ee ? Encryption_Type.GCM : Encryption_Type.NONE
		});
	}
}, QueueTaskStatus;
(function(c) {
	c[c.WAITING = 0] = "WAITING", c[c.RUNNING = 1] = "RUNNING", c[c.COMPLETED = 2] = "COMPLETED";
})(QueueTaskStatus ||= {});
var AsyncQueue = class {
	constructor() {
		this.pendingTasks = /* @__PURE__ */ new Map(), this.taskMutex = new _(), this.nextTaskIndex = 0;
	}
	run(c) {
		return __awaiter(this, void 0, void 0, function* () {
			let F = {
				id: this.nextTaskIndex++,
				enqueuedAt: Date.now(),
				status: QueueTaskStatus.WAITING
			};
			this.pendingTasks.set(F.id, F);
			let I = yield this.taskMutex.lock();
			try {
				return F.executedAt = Date.now(), F.status = QueueTaskStatus.RUNNING, yield c();
			} finally {
				F.status = QueueTaskStatus.COMPLETED, this.pendingTasks.delete(F.id), I();
			}
		});
	}
	flush() {
		return __awaiter(this, void 0, void 0, function* () {
			return this.run(() => __awaiter(this, void 0, void 0, function* () {}));
		});
	}
	snapshot() {
		return Array.from(this.pendingTasks.values());
	}
}, _excluded = ["client"], Emitter = class {
	constructor() {
		_defineProperty(this, "listeners", /* @__PURE__ */ new Map());
	}
	on(c, F) {
		let I = this.listeners.get(c);
		return I || (I = /* @__PURE__ */ new Set(), this.listeners.set(c, I)), I.add(F), { off: () => {
			I.delete(F);
		} };
	}
	emit(c, F) {
		let I = this.listeners.get("*");
		if (I) for (let L of I) L(c, F);
		let L = this.listeners.get(c);
		if (L) for (let c of L) c(F);
	}
	clear() {
		this.listeners.clear();
	}
}, NonSerializableValueError = class extends Error {
	constructor(c, F) {
		super(`non-serializable value at ${c} (${F})`), this.path = c, this.label = F;
	}
}, cloneJsonSafe = (c, F) => cloneNode(c, F, /* @__PURE__ */ new Set()), cloneNode = (c, F, I) => {
	if (c === null) return null;
	switch (typeof c) {
		case "string":
		case "boolean": return c;
		case "number":
			if (!Number.isFinite(c)) throw new NonSerializableValueError(F, describeNonFiniteNumber(c));
			return c;
		case "object": return cloneObject(c, F, I);
		default: throw new NonSerializableValueError(F, typeof c);
	}
}, cloneObject = (c, F, I) => {
	if (I.has(c)) throw new NonSerializableValueError(F, "circular reference");
	if (Array.isArray(c)) {
		if (c.length !== Object.keys(c).length) throw new NonSerializableValueError(F, "sparse array or array with non-index properties");
		I.add(c);
		let L = c.map((c, L) => cloneNode(c, `${F}[${L}]`, I));
		return I.delete(c), L;
	}
	let L = Object.getPrototypeOf(c);
	if (L !== Object.prototype && L !== null) throw new NonSerializableValueError(F, c.constructor?.name ?? "object");
	I.add(c);
	let R = {};
	for (let L of Object.keys(c)) {
		let z = cloneNode(c[L], `${F}.${L}`, I);
		Object.defineProperty(R, L, {
			value: z,
			enumerable: !0,
			writable: !0,
			configurable: !0
		});
	}
	return I.delete(c), R;
}, describeNonFiniteNumber = (c) => Number.isNaN(c) ? "NaN" : c > 0 ? "Infinity" : "-Infinity", cloneDeep = function(c) {
	let F = arguments.length > 1 && arguments[1] !== void 0 ? arguments[1] : /* @__PURE__ */ new Set();
	if (typeof c != "object" || !c || F.has(c)) return c;
	if (Array.isArray(c)) {
		F.add(c);
		let I = c.map((c) => cloneDeep(c, F));
		return F.delete(c), I;
	}
	let I = Object.getPrototypeOf(c);
	if (I !== Object.prototype && I !== null) return c;
	F.add(c);
	let L = {};
	for (let I of Object.keys(c)) {
		let R = cloneDeep(c[I], F);
		Object.defineProperty(L, I, {
			value: R,
			enumerable: !0,
			writable: !0,
			configurable: !0
		});
	}
	return F.delete(c), L;
}, MACHINA_TYPE = Symbol("machina.type"), MAX_TRANSITION_DEPTH = 20, BehavioralFsm = class {
	constructor(c) {
		_defineProperty(this, "id", void 0), _defineProperty(this, "initialState", void 0), _defineProperty(this, MACHINA_TYPE, "BehavioralFsm"), _defineProperty(this, "states", void 0), _defineProperty(this, "emitter", new Emitter()), _defineProperty(this, "clients", /* @__PURE__ */ new WeakMap()), _defineProperty(this, "knownClients", /* @__PURE__ */ new Set()), _defineProperty(this, "childSubscriptions", []), _defineProperty(this, "disposed", !1), _defineProperty(this, "transitionDepth", 0), this.id = c.id, this.initialState = c.initialState, this.states = c.states, this.wrapChildLinks(), this.setupChildSubscriptions();
	}
	handle(c, F) {
		if (this.disposed) return;
		let I = this.getOrCreateClientMeta(c);
		var L = [...arguments].slice(2);
		I.currentActionArgs = L;
		let R = this.states[I.state]?._child;
		if (R && R.canHandle(c, F)) {
			try {
				R.handle(c, F, ...L);
			} finally {
				I.currentActionArgs = void 0;
			}
			return;
		}
		this.handleLocally(c, F, L, I);
	}
	canHandle(c, F) {
		if (this.disposed) return !1;
		let I = this.clients.get(c)?.state ?? this.initialState, L = this.states[I];
		if (L?.[F] ?? L?.["*"]) return !0;
		let R = L?._child;
		return R ? R.canHandle(c, F) : !1;
	}
	reset(c) {
		this.disposed || this.transition(c, this.initialState);
	}
	currentState(c) {
		return this.clients.get(c)?.state;
	}
	transition(c, F) {
		if (this.disposed) return;
		let I = this.getOrCreateClientMeta(c), L = I.state;
		if (F !== L) {
			if (!Object.hasOwn(this.states, F)) {
				this.emitter.emit("invalidstate", {
					stateName: F,
					client: c
				});
				return;
			}
			if (this.transitionDepth++, this.transitionDepth > MAX_TRANSITION_DEPTH) throw this.transitionDepth = 0, Error(`Max transition depth (${MAX_TRANSITION_DEPTH}) exceeded in FSM "${this.id}". Likely an infinite _onEnter → transition loop.`);
			try {
				let R = this.states[L], z = this.states[F];
				if (R != null && R._onExit && typeof R._onExit == "function") {
					let F = this.buildHandlerArgs(c, "", I);
					R._onExit(F);
				}
				I.state = F;
				let B = {
					fromState: L,
					toState: F,
					client: c
				};
				this.emitter.emit("transitioning", B);
				let V;
				if (z != null && z._onEnter && typeof z._onEnter == "function") {
					let F = this.buildHandlerArgs(c, "", I);
					V = z._onEnter(F);
				}
				this.emitter.emit("transitioned", B);
				let H = z?._child;
				H && H.reset(c), this.processQueue(c, I), typeof V == "string" && I.state === F && this.transition(c, V);
			} finally {
				this.transitionDepth--;
			}
		}
	}
	compositeState(c) {
		let F = this.clients.get(c);
		if (!F) return "";
		let I = this.states[F.state]?._child;
		if (I) {
			let L = I.compositeState(c);
			if (L) return `${F.state}.${L}`;
		}
		return F.state;
	}
	rehydrate(c, F) {
		if (this.disposed) return;
		if (typeof F == "string") {
			this.rehydrateCompositePath(c, F);
			return;
		}
		let I = this.planSnapshotWrites(c, F);
		for (let c of I) c();
	}
	dehydrate(c) {
		let F = arguments.length > 1 && arguments[1] !== void 0 ? arguments[1] : !0, I = this.clients.get(c);
		if (!I) return;
		let L = {
			state: I.state,
			deferred: I.deferredQueue.map((c) => this.snapshotDeferredInput(c))
		}, R = this.collectChildSnapshots(c, I.state, F);
		return R && (L.children = R), L;
	}
	planSnapshotWrites(c, F) {
		if (this.disposed) return [];
		let I = F.state, L = F.deferred, R = F.children;
		if (!Object.hasOwn(this.states, I)) throw Error(`rehydrate: unknown state "${I}" in FSM "${this.id}". Valid states: ${Object.keys(this.states).join(", ")}`);
		let z = [];
		if (R) for (let F of Object.keys(R)) {
			if (!Object.hasOwn(this.states, F)) throw Error(`rehydrate: unknown state "${F}" in FSM "${this.id}" referenced by snapshot.children.`);
			let I = this.states[F]?._child;
			if (!I) throw Error(`rehydrate: state "${F}" in FSM "${this.id}" has no _child, but the snapshot has a children["${F}"] entry.`);
			z.push(...I.planRehydrate(c, R[F]));
		}
		let B = L.map((c) => _objectSpread2({
			inputName: c.inputName,
			args: cloneDeep(c.args)
		}, c.untilState === void 0 ? {} : { untilState: c.untilState }));
		return z.push(() => {
			this.clients.has(c) || this.knownClients.add(new WeakRef(c)), this.clients.set(c, {
				state: I,
				deferredQueue: B
			});
		}), z;
	}
	rehydrateCompositePath(c, F) {
		let I = _toArray(F.split(".")), L = I[0], R = _arrayLikeToArray(I).slice(1);
		if (!Object.hasOwn(this.states, L)) throw Error(`rehydrate: unknown state "${L}" in FSM "${this.id}". Valid states: ${Object.keys(this.states).join(", ")}`);
		if (R.length > 0) {
			let I = R.join("."), z = this.states[L]?._child;
			if (!z) throw Error(`rehydrate: state "${L}" in FSM "${this.id}" has no _child, but composite path "${F}" requires one.`);
			z.rehydrate(c, I);
		}
		this.clients.has(c) || this.knownClients.add(new WeakRef(c)), this.clients.set(c, {
			state: L,
			deferredQueue: []
		});
	}
	collectChildSnapshots(c, F, I) {
		let L = /* @__PURE__ */ new Map();
		for (let c of Object.keys(this.states)) {
			let F = this.states[c]?._child;
			if (!F) continue;
			let I = L.get(F.instance);
			I ? I.stateNames.push(c) : L.set(F.instance, {
				childLink: F,
				stateNames: [c]
			});
		}
		let R;
		for (let z of L.values()) {
			let L = z.childLink, B = z.stateNames, V = I && B.includes(F);
			if (L.instance[MACHINA_TYPE] === "Fsm" && !V) continue;
			let H = L.dehydrate(c, V);
			if (H) {
				R ??= {};
				for (let c of B) R[c] = H;
			}
		}
		return R;
	}
	snapshotDeferredInput(c) {
		let F;
		try {
			F = cloneJsonSafe(c.args, "args");
		} catch (F) {
			if (!(F instanceof NonSerializableValueError)) throw F;
			let I = c.untilState ? ` (until "${c.untilState}")` : "";
			throw Error(`dehydrate: deferred input "${c.inputName}"${I} in FSM "${this.id}" has a non-serializable value at ${F.path} (${F.label})`);
		}
		let I = {
			inputName: c.inputName,
			args: F
		};
		return c.untilState !== void 0 && (I.untilState = c.untilState), I;
	}
	on(c, F) {
		return this.disposed ? { off() {} } : this.emitter.on(c, F);
	}
	emit(c, F) {
		this.disposed || this.emitter.emit(c, F);
	}
	dispose(c) {
		this.disposed = !0;
		for (let c of this.childSubscriptions) c.off();
		if (!(c != null && c.preserveChildren)) {
			let c = /* @__PURE__ */ new Set();
			for (let F of Object.keys(this.states)) {
				let I = this.states[F]?._child;
				I && !c.has(I.instance) && (c.add(I.instance), I.dispose());
			}
		}
		this.emitter.clear();
	}
	wrapChildLinks() {
		for (let c of Object.keys(this.states)) {
			let F = this.states[c], I = F?._child;
			if (I) {
				if (typeof I != "object") throw Error(`State "${c}"._child: expected an Fsm or BehavioralFsm instance, got ${String(I)}`);
				if (!(MACHINA_TYPE in I)) throw Error(`State "${c}"._child: expected an Fsm or BehavioralFsm instance, got a plain object`);
				F._child = createChildLink(I);
			}
		}
	}
	setupChildSubscriptions() {
		let c = /* @__PURE__ */ new Set();
		for (let F of Object.keys(this.states)) {
			let I = this.states[F]?._child;
			if (!I || c.has(I.instance)) continue;
			c.add(I.instance);
			let L = I.onAny((c, F) => {
				if (c === "nohandler") {
					let c = F;
					if (c.client !== void 0) this.bubbleNohandler(c.client, I, c.inputName, c.args ?? []);
					else for (let F of this.knownClients) {
						let L = F.deref();
						if (L === void 0) {
							this.knownClients.delete(F);
							continue;
						}
						this.bubbleNohandler(L, I, c.inputName, c.args ?? []);
					}
					return;
				}
				let L = F;
				if (L && typeof L == "object" && "client" in L) this.isChildActiveForClient(L.client, I) && this.emitter.emit(c, F);
				else for (let L of this.knownClients) {
					let R = L.deref();
					if (!R) {
						this.knownClients.delete(L);
						continue;
					}
					if (this.isChildActiveForClient(R, I)) {
						this.emitter.emit(c, F);
						break;
					}
				}
			});
			this.childSubscriptions.push(L);
		}
	}
	bubbleNohandler(c, F, I, L) {
		if (!this.isChildActiveForClient(c, F)) return;
		let R = this.clients.get(c);
		R.currentActionArgs = L, this.handleLocally(c, I, L, R);
	}
	isChildActiveForClient(c, F) {
		var I;
		let L = this.clients.get(c);
		return L ? ((I = this.states[L.state]) == null || (I = I._child) == null ? void 0 : I.instance) === F.instance : !1;
	}
	handleLocally(c, F, I, L) {
		let R = this.states[L.state], z = R?.[F] ?? R?.["*"];
		if (!z) {
			this.emitter.emit("nohandler", {
				inputName: F,
				args: I,
				client: c
			}), L.currentActionArgs = void 0;
			return;
		}
		try {
			this.emitter.emit("handling", {
				inputName: F,
				client: c
			});
			let R = this.buildHandlerArgs(c, F, L), B;
			typeof z == "string" ? B = z : typeof z == "function" && (B = z(R, ...I)), this.emitter.emit("handled", {
				inputName: F,
				client: c
			}), typeof B == "string" && this.transition(c, B);
		} finally {
			L.currentActionArgs = void 0;
		}
	}
	getOrCreateClientMeta(c) {
		let F = this.clients.get(c);
		return F || (F = {
			state: void 0,
			deferredQueue: []
		}, this.clients.set(c, F), this.knownClients.add(new WeakRef(c)), this.transition(c, this.initialState), F);
	}
	buildHandlerArgs(c, F, I) {
		return {
			ctx: c,
			inputName: F,
			defer: (L) => {
				if (!I.currentActionArgs) return;
				let R = {
					inputName: F,
					args: [...I.currentActionArgs],
					untilState: L?.until
				};
				I.deferredQueue.push(R), this.emitter.emit("deferred", {
					inputName: F,
					client: c
				});
			},
			emit: (c, F) => {
				this.emitter.emit(c, F);
			}
		};
	}
	processQueue(c, F) {
		let I = [], L = [];
		for (let c of F.deferredQueue) c.untilState === void 0 || c.untilState === F.state ? I.push(c) : L.push(c);
		F.deferredQueue = L;
		for (let F of I) this.handle(c, F.inputName, ...F.args);
	}
};
function createChildLink(c) {
	if (!c || typeof c != "object") throw Error(`createChildLink: expected an Fsm or BehavioralFsm instance, got ${String(c)}`);
	let F = c[MACHINA_TYPE];
	if (F === "BehavioralFsm") return {
		instance: c,
		canHandle(F, I) {
			return c.canHandle(F, I);
		},
		handle(F, I) {
			var L = [...arguments].slice(2);
			c.handle(F, I, ...L);
		},
		reset(F) {
			c.transition(F, c.initialState);
		},
		onAny(F) {
			return c.on("*", F);
		},
		compositeState(F) {
			return c.compositeState(F);
		},
		rehydrate(F, I) {
			c.rehydrate(F, I);
		},
		dehydrate(F, I) {
			return c.dehydrate(F, I);
		},
		planRehydrate(F, I) {
			return c.planSnapshotWrites(F, I);
		},
		dispose() {
			c.dispose();
		}
	};
	if (F === "Fsm") return {
		instance: c,
		canHandle(F, I) {
			return c.canHandle(I);
		},
		handle(F, I) {
			var L = [...arguments].slice(2);
			c.handle(I, ...L);
		},
		reset(F) {
			c.reset();
		},
		onAny(F) {
			return c.on("*", F);
		},
		compositeState(F) {
			return c.compositeState();
		},
		rehydrate(c, F) {
			throw Error("rehydrate: cannot rehydrate an Fsm child. Fsm owns its own context; rehydrate is only valid for BehavioralFsm hierarchies.");
		},
		dehydrate(c, F) {
			throw Error("dehydrate: cannot dehydrate an Fsm child. Fsm owns its own context; dehydrate is only valid for BehavioralFsm hierarchies.");
		},
		planRehydrate(c, F) {
			throw Error("rehydrate: cannot rehydrate an Fsm child. Fsm owns its own context; rehydrate is only valid for BehavioralFsm hierarchies.");
		},
		dispose() {
			c.dispose();
		}
	};
	throw Error(`createChildLink: expected an Fsm or BehavioralFsm instance, got [MACHINA_TYPE] = ${String(F ?? "undefined")}`);
}
var Fsm = class {
	constructor(c) {
		_defineProperty(this, "id", void 0), _defineProperty(this, "initialState", void 0), _defineProperty(this, MACHINA_TYPE, "Fsm"), _defineProperty(this, "states", void 0), _defineProperty(this, "bfsm", void 0), _defineProperty(this, "context", void 0), _defineProperty(this, "emitter", new Emitter()), _defineProperty(this, "disposed", !1), this.id = c.id, this.initialState = c.initialState, this.context = c.context ?? {}, this.bfsm = new BehavioralFsm(c), this.states = c.states, this.bfsm.on("*", (c, F) => {
			if (F && typeof F == "object" && "client" in F) {
				F.client;
				let I = _objectWithoutProperties(F, _excluded);
				this.emitter.emit(c, I);
			} else this.emitter.emit(c, F);
		}), this.bfsm.transition(this.context, c.initialState);
	}
	handle(c) {
		if (!this.disposed) {
			var F = [...arguments].slice(1);
			this.bfsm.handle(this.context, c, ...F);
		}
	}
	canHandle(c) {
		return this.disposed ? !1 : this.bfsm.canHandle(this.context, c);
	}
	reset() {
		this.disposed || this.bfsm.reset(this.context);
	}
	currentState() {
		return this.bfsm.currentState(this.context);
	}
	transition(c) {
		this.disposed || this.bfsm.transition(this.context, c);
	}
	compositeState() {
		return this.bfsm.compositeState(this.context);
	}
	on(c, F) {
		return this.disposed ? { off() {} } : this.emitter.on(c, F);
	}
	emit(c, F) {
		this.disposed || this.bfsm.emit(c, F);
	}
	dispose(c) {
		this.disposed = !0, this.bfsm.dispose(c), this.emitter.clear();
	}
};
function createFsm(c) {
	return new Fsm(c);
}
function on(c) {
	return c;
}
function isCurrentAttempt(c, F) {
	return F.attemptId === c.attemptId;
}
var attemptEstablished = on((c, F) => {
	let I = c.ctx;
	if (isCurrentAttempt(I, F)) return "connected";
}), startConnect = on((c) => {
	let F = c.ctx;
	return F.attemptId += 1, F.lastError = void 0, "connecting";
}), startReconnect = on((c) => {
	let F = c.ctx;
	return F.attemptId += 1, F.lastError = void 0, "reconnecting";
}), requestClose = on((c, F) => {
	let I = c.ctx;
	return I.closeReason = F.reason, "disconnecting";
}), signalStates = {
	new: {
		connect: startConnect,
		close: requestClose
	},
	connecting: {
		connectComplete: attemptEstablished,
		connectFailed: on((c, F) => {
			let I = c.ctx;
			return I.lastError = F.error, "closed";
		}),
		close: requestClose
	},
	connected: {
		reconnect: startReconnect,
		transportFailed: on((c, F) => {
			let I = c.ctx;
			if (isCurrentAttempt(I, F)) return I.lastError = F.reason, "offline";
		}),
		close: requestClose
	},
	offline: {
		connect: startConnect,
		reconnect: startReconnect,
		close: requestClose
	},
	reconnecting: {
		reconnectComplete: attemptEstablished,
		reconnectFailed: on((c, F) => {
			let I = c.ctx;
			return I.lastError = F.error, F.recoverable ? "offline" : "closed";
		}),
		close: requestClose
	},
	disconnecting: { closeComplete: "closed" },
	closed: {
		connect: startConnect,
		reconnect: startReconnect
	}
};
function createSignalMachine() {
	return createFsm({
		id: "signal",
		initialState: arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : "new",
		context: { attemptId: 0 },
		states: signalStates
	});
}
var WebSocketStream = class {
	get readyState() {
		return this.ws.readyState;
	}
	constructor(c) {
		let F = arguments.length > 1 && arguments[1] !== void 0 ? arguments[1] : {};
		if (F.signal?.aborted) throw new DOMException("This operation was aborted", "AbortError");
		this.url = c;
		let I = new WebSocket(c, F.protocols ?? []);
		I.binaryType = "arraybuffer", this.ws = I;
		let L = function() {
			let c = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : {}, F = c.closeCode, L = c.reason;
			return I.close(F, L);
		};
		this.opened = new TypedPromise((c, F) => {
			let R = () => {
				F(ConnectionError.websocket("Encountered websocket error during connection establishment"));
			};
			I.onopen = () => {
				c({
					readable: new ReadableStream({
						start(c) {
							I.onmessage = (F) => {
								let I = F.data;
								return c.enqueue(I);
							}, I.onerror = (F) => c.error(ConnectionError.websocket(getErrorDescription(F, "websocket"))), I.onclose = (F) => {
								F.wasClean || F.code === 1e3 ? c.close() : c.error(ConnectionError.websocket(`WS closed unexpectedly with code ${F.code}`));
							};
						},
						cancel: L
					}),
					writable: new WritableStream({
						write(c) {
							I.send(c);
						},
						abort() {
							I.close();
						},
						close: L
					}),
					protocol: I.protocol,
					extensions: I.extensions
				}), I.removeEventListener("error", R);
			}, I.addEventListener("error", R);
		}), this.closed = new TypedPromise((c, F) => {
			let L = () => __awaiter(this, void 0, void 0, function* () {
				let L = new TypedPromise((c) => {
					I.readyState !== WebSocket.CLOSED && I.addEventListener("close", (F) => {
						c(F);
					}, { once: !0 });
				}), R = yield TypedPromise.race([sleep(250), L]);
				R ? c(R) : F(ConnectionError.websocket("Encountered unspecified websocket error without a timely close event"));
			});
			I.addEventListener("close", (F) => {
				let R = F.code, z = F.reason;
				c({
					closeCode: R,
					reason: z
				}), I.removeEventListener("error", L);
			}), I.addEventListener("error", L);
		}), F.signal && (F.signal.onabort = () => I.close()), this.close = L;
	}
}, passThroughQueueSignals = [
	"syncState",
	"trickle",
	"offer",
	"answer",
	"simulate",
	"leave"
];
function isRecoverableReconnectError(c) {
	return c instanceof ConnectionError ? c.reason !== ConnectionErrorReason.LeaveRequest && c.reason !== ConnectionErrorReason.NotAllowed : !0;
}
function canPassThroughQueue(c) {
	let F = passThroughQueueSignals.indexOf(c.case) >= 0;
	return livekitLogger.trace("request allowed to bypass queue:", {
		canPass: F,
		req: c
	}), F;
}
var SignalConnectionState;
(function(c) {
	c[c.CONNECTING = 0] = "CONNECTING", c[c.CONNECTED = 1] = "CONNECTED", c[c.RECONNECTING = 2] = "RECONNECTING", c[c.DISCONNECTING = 3] = "DISCONNECTING", c[c.DISCONNECTED = 4] = "DISCONNECTED";
})(SignalConnectionState ||= {});
function lifecycleToConnectionState(c) {
	switch (c) {
		case "connected": return SignalConnectionState.CONNECTED;
		case "connecting": return SignalConnectionState.CONNECTING;
		case "reconnecting": return SignalConnectionState.RECONNECTING;
		case "disconnecting": return SignalConnectionState.DISCONNECTING;
		default: return SignalConnectionState.DISCONNECTED;
	}
}
var MAX_WS_CLOSE_TIME = 250, JOIN_RESPONSE_TIMEOUT = 5e3, SignalClient = class {
	get currentState() {
		return lifecycleToConnectionState(this.lifecycleState);
	}
	get isDisconnected() {
		let c = this.currentState;
		return c === SignalConnectionState.DISCONNECTING || c === SignalConnectionState.DISCONNECTED;
	}
	get lifecycleState() {
		return this.machine.currentState();
	}
	get attemptId() {
		return this.machine.context.attemptId;
	}
	sendLifecycleInput(c) {
		let F = this.lifecycleState;
		return this.machine.handle(c.type, c), this.lifecycleState !== F;
	}
	settleInFlightClose() {
		return __awaiter(this, void 0, void 0, function* () {
			this.log.debug("waiting for an in-flight close to settle before establishing a session"), (yield this.closingLock.lock())();
		});
	}
	get isEstablishingConnection() {
		return this.lifecycleState === "connecting" || this.lifecycleState === "reconnecting";
	}
	getNextRequestId() {
		return this._requestId += 1, this._requestId;
	}
	constructor() {
		let c = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : !1, F = arguments.length > 1 && arguments[1] !== void 0 ? arguments[1] : {};
		this.rtt = 0, this.log = livekitLogger, this._requestId = 0, this.useV0SignalPath = !1, this.resetCallbacks = () => {
			this.onAnswer = void 0, this.onLeave = void 0, this.onLocalTrackPublished = void 0, this.onLocalTrackUnpublished = void 0, this.onNegotiateRequested = void 0, this.onOffer = void 0, this.onRemoteMuteChanged = void 0, this.onSubscribedQualityUpdate = void 0, this.onTokenRefresh = void 0, this.onTrickle = void 0, this.onClose = void 0, this.onMediaSectionsRequirement = void 0;
		}, this.loggerContextCb = F.loggerContextCb, this.log = getLogger(F.loggerName ?? LoggerNames.Signal, () => this.logContext), this.useJSON = c, this.requestQueue = new AsyncQueue(), this.queuedRequests = [], this.closingLock = new _(), this.connectionLock = new _(), this.machine = createSignalMachine(), this.machine.on("transitioned", (c) => {
			let F = c.fromState, I = c.toState;
			this.log.debug(`signal lifecycle: ${F} -> ${I}`);
		}), this.machine.on("nohandler", (c) => {
			let F = c.inputName;
			this.log.debug(`ignoring signal lifecycle input ${F} in state ${this.lifecycleState}`);
		}), this.machine;
	}
	get logContext() {
		return this.loggerContextCb?.call(this) ?? {};
	}
	join(c, F, I, L) {
		return __awaiter(this, arguments, void 0, function(c, F, I, L) {
			var R = this;
			let z = arguments.length > 4 && arguments[4] !== void 0 ? arguments[4] : !1, B = arguments.length > 5 ? arguments[5] : void 0;
			return function* () {
				if (R.lifecycleState === "disconnecting" && (yield R.settleInFlightClose()), !R.sendLifecycleInput({ type: "connect" })) throw ConnectionError.internal(`cannot establish a signal session from '${R.lifecycleState}', close the current one first`);
				R.options = I;
				try {
					return yield R.connect(c, F, I, L, z, B);
				} catch (c) {
					throw R.sendLifecycleInput({
						type: "connectFailed",
						error: c
					}), c;
				}
			}();
		});
	}
	reconnect(c, F, I, L) {
		return __awaiter(this, void 0, void 0, function* () {
			if (!this.options) {
				this.log.warn("attempted to reconnect without signal options being set, ignoring");
				return;
			}
			if (this.lifecycleState === "disconnecting" && (yield this.settleInFlightClose()), !this.sendLifecycleInput({ type: "reconnect" })) throw ConnectionError.internal(`cannot resume the signal session from '${this.lifecycleState}'`);
			this.clearPingInterval();
			try {
				return yield this.connect(c, F, Object.assign(Object.assign({}, this.options), {
					reconnect: !0,
					sid: I,
					reconnectReason: L
				}), void 0, this.useV0SignalPath);
			} catch (c) {
				throw this.sendLifecycleInput({
					type: "reconnectFailed",
					error: c,
					recoverable: isRecoverableReconnectError(c)
				}), c;
			}
		});
	}
	connect(c, F, I, L) {
		return __awaiter(this, arguments, void 0, function(c, F, I, L) {
			var R = this;
			let z = arguments.length > 4 && arguments[4] !== void 0 ? arguments[4] : !1, B = arguments.length > 5 ? arguments[5] : void 0;
			return function* () {
				let V = yield R.connectionLock.lock();
				R.connectOptions = I, R.useV0SignalPath = z;
				let H = getClientInfo(I.clientInfoCapabilities), U = createRtcUrl(c, z ? createConnectionParams(F, H, I) : yield createJoinRequestConnectionParams(F, H, I, B), z).toString(), W = createValidateUrl(U).toString();
				return new Promise((c, F) => __awaiter(R, void 0, void 0, function* () {
					try {
						let R = !1, z = (c) => __awaiter(this, void 0, void 0, function* () {
							if (R) return;
							R = !0;
							let I = getAbortReasonAsString(c instanceof Event ? c.currentTarget : c, "Abort handler called");
							this.streamWriter && !this.isDisconnected ? this.sendLeave().then(() => this.close(I)).catch((c) => {
								this.log.error(c), this.close();
							}) : this.close(), B(), F(c instanceof ConnectionError ? c : ConnectionError.cancelled(I));
						});
						L?.addEventListener("abort", z);
						let B = () => {
							clearTimeout(V), L?.removeEventListener("abort", z);
						}, V = setTimeout(() => {
							z(ConnectionError.timeout("room connection has timed out (signal)"));
						}, I.websocketTimeout), H = new URL(U);
						if (H.searchParams.has("access_token") && H.searchParams.set("access_token", "<redacted>"), this.ws) {
							let c = performance.now();
							yield this.teardownTransport("replaced by a new connection attempt"), this.log.debug(`closed previous ws connection in ${performance.now() - c}ms`);
						}
						let G = this.attemptId;
						this.log.info(`signal connecting to ${H}`, {
							reconnect: I.reconnect,
							reconnectReason: I.reconnectReason
						}), this.ws = new WebSocketStream(U);
						let K = !1;
						this.ws.opened.catch(() => {
							K = !0;
						});
						try {
							this.ws.closed.then((c) => {
								this.isEstablishingConnection && !K && F(ConnectionError.internal(`Websocket got closed during a (re)connection attempt: ${c.reason}`)), this.log.debug("websocket closed", {
									reason: c.reason,
									code: c.closeCode,
									attemptId: G,
									state: this.lifecycleState
								}), this.handleOnClose(c.reason || (c.closeCode === 1e3 ? "server closed the signal connection" : "Unexpected WS error"), G);
							}).catch((c) => {
								this.isEstablishingConnection && !K && F(ConnectionError.internal(`Websocket error during a (re)connection attempt: ${c}`));
							});
							let L = yield this.ws.opened.catch((c) => __awaiter(this, void 0, void 0, function* () {
								if (this.lifecycleState !== "connected") {
									clearTimeout(V), F(yield this.handleConnectionError(c, W));
									return;
								}
								this.handleWSError(c), F(c);
							}));
							if (clearTimeout(V), !L) return;
							let R = L.readable.getReader();
							this.streamWriter = L.writable.getWriter();
							let z;
							try {
								let c = Date.now() + JOIN_RESPONSE_TIMEOUT;
								for (;;) {
									let F = c - Date.now();
									if (F <= 0) throw ConnectionError.timeout("signal connection timed out while waiting for the first message");
									let I, L = yield Promise.race([R.read(), new Promise((c, L) => {
										I = setTimeout(() => {
											L(ConnectionError.timeout("signal connection timed out while waiting for the first message"));
										}, F);
									})]);
									if (clearTimeout(I), !L.value) throw ConnectionError.internal("no message received as first message");
									let B = parseSignalResponse(L.value);
									if (this.lifecycleState === "reconnecting" && B.message?.case !== "reconnect" && B.message?.case !== "leave") {
										this.log.warn("dropping signal message while awaiting reconnect response", { messageCase: B.message?.case });
										continue;
									}
									z = B;
									break;
								}
							} catch (c) {
								R.releaseLock(), F(c), this.close();
								return;
							}
							R.releaseLock();
							let B = this.validateFirstMessage(z, I.reconnect ?? !1);
							if (!B.isValid) {
								F(B.error);
								return;
							}
							z.message?.case === "join" && (this.pingTimeoutDuration = z.message.value.pingTimeout, this.pingIntervalDuration = z.message.value.pingInterval, this.pingTimeoutDuration && this.pingTimeoutDuration > 0 && this.log.debug("ping config", {
								timeout: this.pingTimeoutDuration,
								interval: this.pingIntervalDuration
							}), this.onJoined && this.onJoined(z.message.value)), this.handleSignalConnected(L, V, G), c(B.response);
						} catch (c) {
							F(c);
						} finally {
							B();
						}
					} finally {
						V();
					}
				}));
			}();
		});
	}
	startReadingLoop(c) {
		return __awaiter(this, void 0, void 0, function* () {
			let F = this.attemptId;
			for (;;) {
				this.signalLatency && (yield sleep(this.signalLatency));
				try {
					let F = yield c.read(), I = F.done, L = F.value;
					if (I) break;
					let R = parseSignalResponse(L);
					this.handleSignalResponse(R);
				} catch (c) {
					this.log.error("error reading from signal stream", { error: c }), yield this.handleOnClose("error in reading loop", F);
					break;
				}
			}
		});
	}
	close() {
		return __awaiter(this, arguments, void 0, function() {
			var c = this;
			let F = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : !0, I = arguments.length > 1 && arguments[1] !== void 0 ? arguments[1] : "Close method called on signal client";
			return function* () {
				let L = F && c.sendLifecycleInput({
					type: "close",
					reason: I
				}), R = yield c.closingLock.lock();
				try {
					yield c.teardownTransport(I);
				} finally {
					L && c.sendLifecycleInput({ type: "closeComplete" }), R();
				}
			}();
		});
	}
	teardownTransport(c) {
		return __awaiter(this, void 0, void 0, function* () {
			try {
				if (this.clearPingInterval(), this.ws) {
					this.ws.close({
						closeCode: 1e3,
						reason: c
					});
					let F = this.ws.closed;
					this.ws = void 0, this.streamWriter = void 0, yield Promise.race([F, sleep(MAX_WS_CLOSE_TIME)]);
				}
			} catch (c) {
				this.log.debug("websocket error while closing", { error: c });
			}
		});
	}
	sendOffer(c, F) {
		this.log.debug("sending offer", { offerSdp: c.sdp }), this.sendRequest({
			case: "offer",
			value: toProtoSessionDescription(c, F)
		});
	}
	sendAnswer(c, F) {
		return this.log.debug("sending answer", { answerSdp: c.sdp }), this.sendRequest({
			case: "answer",
			value: toProtoSessionDescription(c, F)
		});
	}
	sendIceCandidate(c, F) {
		return this.log.debug("sending ice candidate", { candidate: c }), this.sendRequest({
			case: "trickle",
			value: new TrickleRequest({
				candidateInit: JSON.stringify(c),
				target: F
			})
		});
	}
	sendMuteTrack(c, F) {
		return this.sendRequest({
			case: "mute",
			value: new MuteTrackRequest({
				sid: c,
				muted: F
			})
		});
	}
	sendAddTrack(c) {
		return this.sendRequest({
			case: "addTrack",
			value: c
		});
	}
	sendUpdateLocalMetadata(c, F) {
		return __awaiter(this, arguments, void 0, function(c, F) {
			var I = this;
			let L = arguments.length > 2 && arguments[2] !== void 0 ? arguments[2] : {};
			return function* () {
				let R = I.getNextRequestId();
				return yield I.sendRequest({
					case: "updateMetadata",
					value: new UpdateParticipantMetadata({
						requestId: R,
						metadata: c,
						name: F,
						attributes: L
					})
				}), R;
			}();
		});
	}
	sendUpdateTrackSettings(c) {
		this.sendRequest({
			case: "trackSetting",
			value: c
		});
	}
	sendUpdateSubscription(c) {
		return this.sendRequest({
			case: "subscription",
			value: c
		});
	}
	sendSyncState(c) {
		return this.sendRequest({
			case: "syncState",
			value: c
		});
	}
	sendUpdateVideoLayers(c, F) {
		return this.sendRequest({
			case: "updateLayers",
			value: new UpdateVideoLayers({
				trackSid: c,
				layers: F
			})
		});
	}
	sendUpdateSubscriptionPermissions(c, F) {
		return this.sendRequest({
			case: "subscriptionPermission",
			value: new SubscriptionPermission({
				allParticipants: c,
				trackPermissions: F
			})
		});
	}
	sendSimulateScenario(c) {
		return this.sendRequest({
			case: "simulate",
			value: c
		});
	}
	sendPing() {
		return Promise.all([this.sendRequest({
			case: "ping",
			value: protoInt64.parse(Date.now())
		}), this.sendRequest({
			case: "pingReq",
			value: new Ping({
				timestamp: protoInt64.parse(Date.now()),
				rtt: protoInt64.parse(this.rtt)
			})
		})]);
	}
	sendUpdateLocalAudioTrack(c, F) {
		return this.sendRequest({
			case: "updateAudioTrack",
			value: new UpdateLocalAudioTrack({
				trackSid: c,
				features: F
			})
		});
	}
	sendLeave() {
		return this.sendRequest({
			case: "leave",
			value: new LeaveRequest({
				reason: DisconnectReason.CLIENT_INITIATED,
				action: LeaveRequest_Action.DISCONNECT
			})
		});
	}
	sendPublishDataTrackRequest(c, F, I) {
		return this.sendRequest({
			case: "publishDataTrackRequest",
			value: new PublishDataTrackRequest({
				pubHandle: c,
				name: F,
				encryption: I ? Encryption_Type.GCM : Encryption_Type.NONE
			})
		});
	}
	sendUnPublishDataTrackRequest(c) {
		return this.sendRequest({
			case: "unpublishDataTrackRequest",
			value: new UnpublishDataTrackRequest({ pubHandle: c })
		});
	}
	sendUpdateDataSubscription(c, F) {
		return this.sendRequest({
			case: "updateDataSubscription",
			value: new UpdateDataSubscription({ updates: [new UpdateDataSubscription_Update({
				trackSid: c,
				subscribe: F
			})] })
		});
	}
	sendRequest(c) {
		return __awaiter(this, arguments, void 0, function(c) {
			var F = this;
			let I = arguments.length > 1 && arguments[1] !== void 0 ? arguments[1] : !1;
			return function* () {
				let L = !I && !canPassThroughQueue(c), R = F.lifecycleState === "reconnecting" || F.queuedRequests.length > 0;
				if (L && R) {
					F.queuedRequests.push(() => __awaiter(F, void 0, void 0, function* () {
						yield this.sendRequest(c, !0);
					}));
					return;
				}
				I || (yield F.requestQueue.flush()), F.signalLatency && (yield sleep(F.signalLatency));
				let z = c.case === "leave" && !!F.streamWriter;
				if (F.isDisconnected && !z) {
					F.log.debug(`skipping signal request (type: ${c.case}) - SignalClient disconnected`);
					return;
				}
				if (!F.streamWriter) {
					F.log.error(`cannot send signal request before connected, type: ${c?.case}`);
					return;
				}
				let B = new SignalRequest({ message: c });
				try {
					F.useJSON ? yield F.streamWriter.write(B.toJsonString()) : yield F.streamWriter.write(B.toBinary().buffer);
				} catch (c) {
					F.log.error("error sending signal message", { error: c });
				}
			}();
		});
	}
	handleSignalResponse(c) {
		let F = c.message;
		if (F == null) {
			this.log.debug("received unsupported message");
			return;
		}
		let I = !1;
		if (F.case === "answer") {
			let c = fromProtoSessionDescription(F.value);
			this.onAnswer && this.onAnswer(c, F.value.id, F.value.midToTrackId);
		} else if (F.case === "offer") {
			let c = fromProtoSessionDescription(F.value);
			this.onOffer && this.onOffer(c, F.value.id, F.value.midToTrackId);
		} else if (F.case === "trickle") {
			let c = JSON.parse(F.value.candidateInit);
			this.onTrickle && this.onTrickle(c, F.value.target);
		} else F.case === "update" ? this.onParticipantUpdate && this.onParticipantUpdate(F.value.participants ?? []) : F.case === "trackPublished" ? this.onLocalTrackPublished && this.onLocalTrackPublished(F.value) : F.case === "speakersChanged" ? this.onSpeakersChanged && this.onSpeakersChanged(F.value.speakers ?? []) : F.case === "leave" ? this.onLeave && this.onLeave(F.value) : F.case === "mute" ? this.onRemoteMuteChanged && this.onRemoteMuteChanged(F.value.sid, F.value.muted) : F.case === "roomUpdate" ? this.onRoomUpdate && F.value.room && this.onRoomUpdate(F.value.room) : F.case === "connectionQuality" ? this.onConnectionQuality && this.onConnectionQuality(F.value) : F.case === "streamStateUpdate" ? this.onStreamStateUpdate && this.onStreamStateUpdate(F.value) : F.case === "subscribedQualityUpdate" ? this.onSubscribedQualityUpdate && this.onSubscribedQualityUpdate(F.value) : F.case === "subscriptionPermissionUpdate" ? this.onSubscriptionPermissionUpdate && this.onSubscriptionPermissionUpdate(F.value) : F.case === "refreshToken" ? this.onTokenRefresh && this.onTokenRefresh(F.value) : F.case === "trackUnpublished" ? this.onLocalTrackUnpublished && this.onLocalTrackUnpublished(F.value) : F.case === "subscriptionResponse" ? this.onSubscriptionError && this.onSubscriptionError(F.value) : F.case === "pong" || (F.case === "pongResp" ? (this.rtt = Date.now() - Number.parseInt(F.value.lastPingTimestamp.toString()), this.resetPingTimeout(), I = !0) : F.case === "requestResponse" ? this.onRequestResponse && this.onRequestResponse(F.value) : F.case === "trackSubscribed" ? this.onLocalTrackSubscribed && this.onLocalTrackSubscribed(F.value.trackSid) : F.case === "roomMoved" ? (this.onTokenRefresh && this.onTokenRefresh(F.value.token), this.onRoomMoved && this.onRoomMoved(F.value)) : F.case === "mediaSectionsRequirement" ? this.onMediaSectionsRequirement && this.onMediaSectionsRequirement(F.value) : F.case === "publishDataTrackResponse" ? this.onPublishDataTrackResponse && this.onPublishDataTrackResponse(F.value) : F.case === "unpublishDataTrackResponse" ? this.onUnPublishDataTrackResponse && this.onUnPublishDataTrackResponse(F.value) : F.case === "dataTrackSubscriberHandles" ? this.onDataTrackSubscriberHandles && this.onDataTrackSubscriberHandles(F.value) : this.log.debug("unsupported message", { msgCase: F.case }));
		I || this.resetPingTimeout();
	}
	setReconnected() {
		for (; this.queuedRequests.length > 0;) {
			let c = this.queuedRequests.shift();
			c && this.requestQueue.run(c);
		}
	}
	handleOnClose(c) {
		return __awaiter(this, arguments, void 0, function(c) {
			var F = this;
			let I = arguments.length > 1 && arguments[1] !== void 0 ? arguments[1] : this.attemptId, L = arguments.length > 2 ? arguments[2] : void 0;
			return function* () {
				let R = F.onClose;
				if (!F.sendLifecycleInput({
					type: "transportFailed",
					attemptId: I,
					reason: c
				})) {
					F.log.debug(`ignoring transport close in state ${F.lifecycleState}`, {
						reason: c,
						attemptId: I,
						currentAttemptId: F.attemptId
					});
					return;
				}
				yield F.teardownTransport(c), F.log.info(`websocket connection closed: ${c}`, { reason: c }), L && (F.log.info(`waiting for ${L}ms until reconnecting signal`), yield sleep(L)), R && R(c);
			}();
		});
	}
	handleWSError(c) {
		this.log.error("websocket error", { error: c });
	}
	resetPingTimeout() {
		if (this.clearPingTimeout(), !this.pingTimeoutDuration) {
			this.log.warn("ping timeout duration not set");
			return;
		}
		this.pingTimeout = CriticalTimers.setTimeout(() => {
			this.log.warn(`ping timeout triggered. last pong received at: ${(/* @__PURE__ */ new Date(Date.now() - this.pingTimeoutDuration * 1e3)).toUTCString()}`), this.handleOnClose("ping timeout");
		}, this.pingTimeoutDuration * 1e3);
	}
	clearPingTimeout() {
		this.pingTimeout && CriticalTimers.clearTimeout(this.pingTimeout);
	}
	startPingInterval() {
		if (this.clearPingInterval(), this.resetPingTimeout(), !this.pingIntervalDuration) {
			this.log.warn("ping interval duration not set");
			return;
		}
		this.log.debug("start ping interval"), this.pingInterval = CriticalTimers.setInterval(() => {
			this.sendPing();
		}, this.pingIntervalDuration * 1e3);
	}
	clearPingInterval() {
		this.log.debug("clearing ping interval"), this.clearPingTimeout(), this.pingInterval && CriticalTimers.clearInterval(this.pingInterval);
	}
	handleSignalConnected(c, F, I) {
		if (clearTimeout(F), !this.sendLifecycleInput(this.lifecycleState === "reconnecting" ? {
			type: "reconnectComplete",
			attemptId: I
		} : {
			type: "connectComplete",
			attemptId: I
		})) {
			this.log.debug("discarding a connection whose attempt no longer owns the session", {
				attemptId: I,
				currentAttemptId: this.attemptId,
				state: this.lifecycleState
			});
			return;
		}
		this.log.info("signal connected"), this.startPingInterval(), this.startReadingLoop(c.readable.getReader());
	}
	validateFirstMessage(c, F) {
		return c.message?.case === "join" || this.lifecycleState === "reconnecting" && c.message?.case === "reconnect" ? {
			isValid: !0,
			response: c.message.value
		} : this.isEstablishingConnection && c.message?.case === "leave" ? {
			isValid: !1,
			error: ConnectionError.leaveRequest("Received leave request while trying to (re)connect", c.message.value.reason)
		} : F ? {
			isValid: !1,
			error: ConnectionError.internal("Unexpected first message")
		} : {
			isValid: !1,
			error: ConnectionError.internal(`did not receive join response, got ${c.message?.case} instead`)
		};
	}
	handleConnectionError(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			try {
				let I = yield fetch(F);
				switch (I.status) {
					case 404:
						let c = yield I.text();
						return c.includes("requested room does not exist") ? ConnectionError.notAllowed(c, I.status) : ConnectionError.serviceNotFound("v1 RTC path not found. Consider upgrading your LiveKit server version", "v0-rtc");
					case 401:
					case 403:
						let F = yield I.text();
						return ConnectionError.notAllowed(F, I.status);
					default: break;
				}
				return c instanceof ConnectionError ? c : ConnectionError.internal(`Encountered unknown websocket error during connection: ${c}`, {
					status: I.status,
					statusText: I.statusText
				});
			} catch (c) {
				return c instanceof ConnectionError ? c : ConnectionError.serverUnreachable(c instanceof Error ? c.message : "server was not reachable");
			}
		});
	}
};
function fromProtoSessionDescription(c) {
	let F = {
		type: "offer",
		sdp: c.sdp
	};
	switch (c.type) {
		case "answer":
		case "offer":
		case "pranswer":
		case "rollback":
			F.type = c.type;
			break;
	}
	return F;
}
function toProtoSessionDescription(c, F) {
	return new SessionDescription({
		sdp: c.sdp,
		type: c.type,
		id: F
	});
}
function createConnectionParams(c, F, I) {
	let L = new URLSearchParams();
	return I.reconnect && (L.set("reconnect", "1"), I.sid && L.set("sid", I.sid)), L.set("auto_subscribe", I.autoSubscribe ? "1" : "0"), L.set("sdk", isReactNative() ? "reactnative" : "js"), L.set("version", F.version), L.set("protocol", F.protocol.toString()), L.set("client_protocol", F.clientProtocol.toString()), F.deviceModel && L.set("device_model", F.deviceModel), F.os && L.set("os", F.os), F.osVersion && L.set("os_version", F.osVersion), F.browser && L.set("browser", F.browser), F.browserVersion && L.set("browser_version", F.browserVersion), I.adaptiveStream && L.set("adaptive_stream", "1"), I.disableIceLite && L.set("disable_ice_lite", "1"), I.subscriberAllowPause !== void 0 && L.set("subscriber_allow_pause", I.subscriberAllowPause ? "1" : "0"), I.reconnectReason && L.set("reconnect_reason", I.reconnectReason.toString()), navigator.connection?.type && L.set("network", navigator.connection.type), L;
}
function createJoinRequestConnectionParams(c, F, I, L) {
	return __awaiter(this, void 0, void 0, function* () {
		let c = new URLSearchParams(), R = new JoinRequest({
			clientInfo: F,
			connectionSettings: new ConnectionSettings({
				autoSubscribe: !!I.autoSubscribe,
				adaptiveStream: !!I.adaptiveStream,
				disableIceLite: !!I.disableIceLite,
				subscriberAllowPause: I.subscriberAllowPause
			}),
			reconnect: !!I.reconnect,
			participantSid: I.sid ? I.sid : void 0,
			publisherOffer: L
		});
		I.reconnectReason && (R.reconnectReason = I.reconnectReason);
		let z = R.toBinary(), B, V;
		if (isCompressionStreamSupported()) {
			let c = new CompressionStream("gzip"), F = c.writable.getWriter();
			F.write(new Uint8Array(z)), F.close();
			let I = [], L = c.readable.getReader();
			for (;;) {
				let c = yield L.read(), F = c.done, R = c.value;
				if (F) break;
				I.push(R);
			}
			let R = I.reduce((c, F) => c + F.length, 0), H = new Uint8Array(R), U = 0;
			for (let c of I) H.set(c, U), U += c.length;
			B = H, V = WrappedJoinRequest_Compression.GZIP;
		} else B = z, V = WrappedJoinRequest_Compression.NONE;
		let H = new WrappedJoinRequest({
			joinRequest: B,
			compression: V
		}).toBinary();
		return c.set("join_request", ((c) => {
			let F = Array.from(c, (c) => String.fromCodePoint(c)).join("");
			return btoa(F);
		})(H).replace(/\+/g, "-").replace(/\//g, "_")), c;
	});
}
var TTLMap = class {
	constructor(c) {
		this._map = /* @__PURE__ */ new Map(), this._lastCleanup = 0, this.ttl = c;
	}
	set(c, F) {
		let I = Date.now();
		I - this._lastCleanup > this.ttl / 2 && this.cleanup();
		let L = I + this.ttl;
		return this._map.set(c, {
			value: F,
			expiresAt: L
		}), this;
	}
	get(c) {
		let F = this._map.get(c);
		if (F) {
			if (F.expiresAt < Date.now()) {
				this._map.delete(c);
				return;
			}
			return F.value;
		}
	}
	has(c) {
		let F = this._map.get(c);
		return F ? F.expiresAt < Date.now() ? (this._map.delete(c), !1) : !0 : !1;
	}
	delete(c) {
		return this._map.delete(c);
	}
	clear() {
		this._map.clear();
	}
	cleanup() {
		let c = Date.now();
		for (let I of this._map.entries()) {
			var F = _slicedToArray(I, 2);
			let L = F[0];
			F[1].expiresAt < c && this._map.delete(L);
		}
		this._lastCleanup = c;
	}
	get size() {
		return this.cleanup(), this._map.size;
	}
	forEach(c) {
		this.cleanup();
		for (let I of this._map.entries()) {
			var F = _slicedToArray(I, 2);
			let L = F[0], R = F[1];
			R.expiresAt >= Date.now() && c(R.value, L, this.asValueMap());
		}
	}
	map(c) {
		this.cleanup();
		let F = [], I = this.asValueMap();
		for (let R of I.entries()) {
			var L = _slicedToArray(R, 2);
			let z = L[0], B = L[1];
			F.push(c(B, z, I));
		}
		return F;
	}
	asValueMap() {
		let c = /* @__PURE__ */ new Map();
		for (let I of this._map.entries()) {
			var F = _slicedToArray(I, 2);
			let L = F[0], R = F[1];
			R.expiresAt >= Date.now() && c.set(L, R.value);
		}
		return c;
	}
}, lib = {}, parser = {}, grammar = { exports: {} }, hasRequiredGrammar;
function requireGrammar() {
	if (hasRequiredGrammar) return grammar.exports;
	hasRequiredGrammar = 1;
	var c = grammar.exports = {
		v: [{
			name: "version",
			reg: /^(\d*)$/
		}],
		o: [{
			name: "origin",
			reg: /^(\S*) (\d*) (\d*) (\S*) IP(\d) (\S*)/,
			names: [
				"username",
				"sessionId",
				"sessionVersion",
				"netType",
				"ipVer",
				"address"
			],
			format: "%s %s %d %s IP%d %s"
		}],
		s: [{ name: "name" }],
		i: [{ name: "description" }],
		u: [{ name: "uri" }],
		e: [{ name: "email" }],
		p: [{ name: "phone" }],
		z: [{ name: "timezones" }],
		r: [{ name: "repeats" }],
		t: [{
			name: "timing",
			reg: /^(\d*) (\d*)/,
			names: ["start", "stop"],
			format: "%d %d"
		}],
		c: [{
			name: "connection",
			reg: /^IN IP(\d) (\S*)/,
			names: ["version", "ip"],
			format: "IN IP%d %s"
		}],
		b: [{
			push: "bandwidth",
			reg: /^(TIAS|AS|CT|RR|RS):(\d*)/,
			names: ["type", "limit"],
			format: "%s:%s"
		}],
		m: [{
			reg: /^(\w*) (\d*) ([\w/]*)(?: (.*))?/,
			names: [
				"type",
				"port",
				"protocol",
				"payloads"
			],
			format: "%s %d %s %s"
		}],
		a: [
			{
				push: "rtp",
				reg: /^rtpmap:(\d*) ([\w\-.]*)(?:\s*\/(\d*)(?:\s*\/(\S*))?)?/,
				names: [
					"payload",
					"codec",
					"rate",
					"encoding"
				],
				format: function(c) {
					return c.encoding ? "rtpmap:%d %s/%s/%s" : c.rate ? "rtpmap:%d %s/%s" : "rtpmap:%d %s";
				}
			},
			{
				push: "fmtp",
				reg: /^fmtp:(\d*) ([\S| ]*)/,
				names: ["payload", "config"],
				format: "fmtp:%d %s"
			},
			{
				name: "control",
				reg: /^control:(.*)/,
				format: "control:%s"
			},
			{
				name: "rtcp",
				reg: /^rtcp:(\d*)(?: (\S*) IP(\d) (\S*))?/,
				names: [
					"port",
					"netType",
					"ipVer",
					"address"
				],
				format: function(c) {
					return c.address == null ? "rtcp:%d" : "rtcp:%d %s IP%d %s";
				}
			},
			{
				push: "rtcpFbTrrInt",
				reg: /^rtcp-fb:(\*|\d*) trr-int (\d*)/,
				names: ["payload", "value"],
				format: "rtcp-fb:%s trr-int %d"
			},
			{
				push: "rtcpFb",
				reg: /^rtcp-fb:(\*|\d*) ([\w-_]*)(?: ([\w-_]*))?/,
				names: [
					"payload",
					"type",
					"subtype"
				],
				format: function(c) {
					return c.subtype == null ? "rtcp-fb:%s %s" : "rtcp-fb:%s %s %s";
				}
			},
			{
				push: "ext",
				reg: /^extmap:(\d+)(?:\/(\w+))?(?: (urn:ietf:params:rtp-hdrext:encrypt))? (\S*)(?: (\S*))?/,
				names: [
					"value",
					"direction",
					"encrypt-uri",
					"uri",
					"config"
				],
				format: function(c) {
					return "extmap:%d" + (c.direction ? "/%s" : "%v") + (c["encrypt-uri"] ? " %s" : "%v") + " %s" + (c.config ? " %s" : "");
				}
			},
			{
				name: "extmapAllowMixed",
				reg: /^(extmap-allow-mixed)/
			},
			{
				push: "crypto",
				reg: /^crypto:(\d*) ([\w_]*) (\S*)(?: (\S*))?/,
				names: [
					"id",
					"suite",
					"config",
					"sessionConfig"
				],
				format: function(c) {
					return c.sessionConfig == null ? "crypto:%d %s %s" : "crypto:%d %s %s %s";
				}
			},
			{
				name: "setup",
				reg: /^setup:(\w*)/,
				format: "setup:%s"
			},
			{
				name: "connectionType",
				reg: /^connection:(new|existing)/,
				format: "connection:%s"
			},
			{
				name: "mid",
				reg: /^mid:([^\s]*)/,
				format: "mid:%s"
			},
			{
				name: "msid",
				reg: /^msid:(.*)/,
				format: "msid:%s"
			},
			{
				name: "ptime",
				reg: /^ptime:(\d*(?:\.\d*)*)/,
				format: "ptime:%d"
			},
			{
				name: "maxptime",
				reg: /^maxptime:(\d*(?:\.\d*)*)/,
				format: "maxptime:%d"
			},
			{
				name: "direction",
				reg: /^(sendrecv|recvonly|sendonly|inactive)/
			},
			{
				name: "icelite",
				reg: /^(ice-lite)/
			},
			{
				name: "iceUfrag",
				reg: /^ice-ufrag:(\S*)/,
				format: "ice-ufrag:%s"
			},
			{
				name: "icePwd",
				reg: /^ice-pwd:(\S*)/,
				format: "ice-pwd:%s"
			},
			{
				name: "fingerprint",
				reg: /^fingerprint:(\S*) (\S*)/,
				names: ["type", "hash"],
				format: "fingerprint:%s %s"
			},
			{
				push: "candidates",
				reg: /^candidate:(\S*) (\d*) (\S*) (\d*) (\S*) (\d*) typ (\S*)(?: raddr (\S*) rport (\d*))?(?: tcptype (\S*))?(?: generation (\d*))?(?: network-id (\d*))?(?: network-cost (\d*))?/,
				names: [
					"foundation",
					"component",
					"transport",
					"priority",
					"ip",
					"port",
					"type",
					"raddr",
					"rport",
					"tcptype",
					"generation",
					"network-id",
					"network-cost"
				],
				format: function(c) {
					var F = "candidate:%s %d %s %d %s %d typ %s";
					return F += c.raddr == null ? "%v%v" : " raddr %s rport %d", F += c.tcptype == null ? "%v" : " tcptype %s", c.generation != null && (F += " generation %d"), F += c["network-id"] == null ? "%v" : " network-id %d", F += c["network-cost"] == null ? "%v" : " network-cost %d", F;
				}
			},
			{
				name: "endOfCandidates",
				reg: /^(end-of-candidates)/
			},
			{
				name: "remoteCandidates",
				reg: /^remote-candidates:(.*)/,
				format: "remote-candidates:%s"
			},
			{
				name: "iceOptions",
				reg: /^ice-options:(\S*)/,
				format: "ice-options:%s"
			},
			{
				push: "ssrcs",
				reg: /^ssrc:(\d*) ([\w_-]*)(?::(.*))?/,
				names: [
					"id",
					"attribute",
					"value"
				],
				format: function(c) {
					var F = "ssrc:%d";
					return c.attribute != null && (F += " %s", c.value != null && (F += ":%s")), F;
				}
			},
			{
				push: "ssrcGroups",
				reg: /^ssrc-group:([\x21\x23\x24\x25\x26\x27\x2A\x2B\x2D\x2E\w]*) (.*)/,
				names: ["semantics", "ssrcs"],
				format: "ssrc-group:%s %s"
			},
			{
				name: "msidSemantic",
				reg: /^msid-semantic:\s?(\w*) (\S*)/,
				names: ["semantic", "token"],
				format: "msid-semantic: %s %s"
			},
			{
				push: "groups",
				reg: /^group:(\w*) (.*)/,
				names: ["type", "mids"],
				format: "group:%s %s"
			},
			{
				name: "rtcpMux",
				reg: /^(rtcp-mux)/
			},
			{
				name: "rtcpRsize",
				reg: /^(rtcp-rsize)/
			},
			{
				name: "sctpmap",
				reg: /^sctpmap:([\w_/]*) (\S*)(?: (\S*))?/,
				names: [
					"sctpmapNumber",
					"app",
					"maxMessageSize"
				],
				format: function(c) {
					return c.maxMessageSize == null ? "sctpmap:%s %s" : "sctpmap:%s %s %s";
				}
			},
			{
				name: "xGoogleFlag",
				reg: /^x-google-flag:([^\s]*)/,
				format: "x-google-flag:%s"
			},
			{
				push: "rids",
				reg: /^rid:([\d\w]+) (\w+)(?: ([\S| ]*))?/,
				names: [
					"id",
					"direction",
					"params"
				],
				format: function(c) {
					return c.params ? "rid:%s %s %s" : "rid:%s %s";
				}
			},
			{
				push: "imageattrs",
				reg: /* @__PURE__ */ RegExp("^imageattr:(\\d+|\\*)[\\s\\t]+(send|recv)[\\s\\t]+(\\*|\\[\\S+\\](?:[\\s\\t]+\\[\\S+\\])*)(?:[\\s\\t]+(recv|send)[\\s\\t]+(\\*|\\[\\S+\\](?:[\\s\\t]+\\[\\S+\\])*))?"),
				names: [
					"pt",
					"dir1",
					"attrs1",
					"dir2",
					"attrs2"
				],
				format: function(c) {
					return "imageattr:%s %s %s" + (c.dir2 ? " %s %s" : "");
				}
			},
			{
				name: "simulcast",
				reg: /* @__PURE__ */ RegExp("^simulcast:(send|recv) ([a-zA-Z0-9\\-_~;,]+)(?:\\s?(send|recv) ([a-zA-Z0-9\\-_~;,]+))?$"),
				names: [
					"dir1",
					"list1",
					"dir2",
					"list2"
				],
				format: function(c) {
					return "simulcast:%s %s" + (c.dir2 ? " %s %s" : "");
				}
			},
			{
				name: "simulcast_03",
				reg: /^simulcast:[\s\t]+([\S+\s\t]+)$/,
				names: ["value"],
				format: "simulcast: %s"
			},
			{
				name: "framerate",
				reg: /^framerate:(\d+(?:$|\.\d+))/,
				format: "framerate:%s"
			},
			{
				name: "sourceFilter",
				reg: /^source-filter: *(excl|incl) (\S*) (IP4|IP6|\*) (\S*) (.*)/,
				names: [
					"filterMode",
					"netType",
					"addressTypes",
					"destAddress",
					"srcList"
				],
				format: "source-filter: %s %s %s %s %s"
			},
			{
				name: "bundleOnly",
				reg: /^(bundle-only)/
			},
			{
				name: "label",
				reg: /^label:(.+)/,
				format: "label:%s"
			},
			{
				name: "sctpPort",
				reg: /^sctp-port:(\d+)$/,
				format: "sctp-port:%s"
			},
			{
				name: "maxMessageSize",
				reg: /^max-message-size:(\d+)$/,
				format: "max-message-size:%s"
			},
			{
				push: "tsRefClocks",
				reg: /^ts-refclk:([^\s=]*)(?:=(\S*))?/,
				names: ["clksrc", "clksrcExt"],
				format: function(c) {
					return "ts-refclk:%s" + (c.clksrcExt == null ? "" : "=%s");
				}
			},
			{
				name: "mediaClk",
				reg: /^mediaclk:(?:id=(\S*))? *([^\s=]*)(?:=(\S*))?(?: *rate=(\d+)\/(\d+))?/,
				names: [
					"id",
					"mediaClockName",
					"mediaClockValue",
					"rateNumerator",
					"rateDenominator"
				],
				format: function(c) {
					var F = "mediaclk:";
					return F += c.id == null ? "%v%s" : "id=%s %s", F += c.mediaClockValue == null ? "" : "=%s", F += c.rateNumerator == null ? "" : " rate=%s", F += c.rateDenominator == null ? "" : "/%s", F;
				}
			},
			{
				name: "keywords",
				reg: /^keywds:(.+)$/,
				format: "keywds:%s"
			},
			{
				name: "content",
				reg: /^content:(.+)/,
				format: "content:%s"
			},
			{
				name: "bfcpFloorCtrl",
				reg: /^floorctrl:(c-only|s-only|c-s)/,
				format: "floorctrl:%s"
			},
			{
				name: "bfcpConfId",
				reg: /^confid:(\d+)/,
				format: "confid:%s"
			},
			{
				name: "bfcpUserId",
				reg: /^userid:(\d+)/,
				format: "userid:%s"
			},
			{
				name: "bfcpFloorId",
				reg: /^floorid:(.+) (?:m-stream|mstrm):(.+)/,
				names: ["id", "mStream"],
				format: "floorid:%s mstrm:%s"
			},
			{
				push: "invalid",
				names: ["value"]
			}
		]
	};
	return Object.keys(c).forEach(function(F) {
		c[F].forEach(function(c) {
			c.reg ||= /(.*)/, c.format ||= "%s";
		});
	}), grammar.exports;
}
var hasRequiredParser;
function requireParser() {
	return hasRequiredParser ? parser : (hasRequiredParser = 1, (function(c) {
		var F = function(c) {
			return String(Number(c)) === c ? Number(c) : c;
		}, I = function(c, I, L, R) {
			if (R && !L) I[R] = F(c[1]);
			else for (var z = 0; z < L.length; z += 1) c[z + 1] != null && (I[L[z]] = F(c[z + 1]));
		}, L = function(c, F, L) {
			var R = c.name && c.names;
			c.push && !F[c.push] ? F[c.push] = [] : R && !F[c.name] && (F[c.name] = {});
			var z = c.push ? {} : R ? F[c.name] : F;
			I(L.match(c.reg), z, c.names, c.name), c.push && F[c.push].push(z);
		}, R = requireGrammar(), z = RegExp.prototype.test.bind(/^([a-z])=(.*)/);
		c.parse = function(c) {
			var F = {}, I = [], B = F;
			return c.split(/(\r\n|\r|\n)/).filter(z).forEach(function(c) {
				var F = c[0], z = c.slice(2);
				F === "m" && (I.push({
					rtp: [],
					fmtp: []
				}), B = I[I.length - 1]);
				for (var V = 0; V < (R[F] || []).length; V += 1) {
					var H = R[F][V];
					if (H.reg.test(z)) return L(H, B, z);
				}
			}), F.media = I, F;
		};
		var B = function(c, I) {
			var L = I.split(/=(.+)/, 2);
			return L.length === 2 ? c[L[0]] = F(L[1]) : L.length === 1 && I.length > 1 && (c[L[0]] = void 0), c;
		};
		c.parseParams = function(c) {
			return c.split(/;\s?/).reduce(B, {});
		}, c.parseFmtpConfig = c.parseParams, c.parsePayloads = function(c) {
			return c.toString().split(" ").map(Number);
		}, c.parseRemoteCandidates = function(c) {
			for (var I = [], L = c.split(" ").map(F), R = 0; R < L.length; R += 3) I.push({
				component: L[R],
				ip: L[R + 1],
				port: L[R + 2]
			});
			return I;
		}, c.parseImageAttributes = function(c) {
			return c.split(" ").map(function(c) {
				return c.substring(1, c.length - 1).split(",").reduce(B, {});
			});
		}, c.parseSimulcastStreamList = function(c) {
			return c.split(";").map(function(c) {
				return c.split(",").map(function(c) {
					var I, L = !1;
					return c[0] === "~" ? (I = F(c.substring(1, c.length)), L = !0) : I = F(c), {
						scid: I,
						paused: L
					};
				});
			});
		};
	})(parser), parser);
}
var writer, hasRequiredWriter;
function requireWriter() {
	if (hasRequiredWriter) return writer;
	hasRequiredWriter = 1;
	var c = requireGrammar(), F = /%[sdv%]/g, I = function(c) {
		var I = 1, L = arguments, R = L.length;
		return c.replace(F, function(c) {
			if (I >= R) return c;
			var F = L[I];
			switch (I += 1, c) {
				case "%%": return "%";
				case "%s": return String(F);
				case "%d": return Number(F);
				case "%v": return "";
			}
		});
	}, L = function(c, F, L) {
		var R = F.format instanceof Function ? F.format(F.push ? L : L[F.name]) : F.format, z = [c + "=" + R];
		if (F.names) for (var B = 0; B < F.names.length; B += 1) {
			var V = F.names[B];
			F.name ? z.push(L[F.name][V]) : z.push(L[F.names[B]]);
		}
		else z.push(L[F.name]);
		return I.apply(null, z);
	}, R = [
		"v",
		"o",
		"s",
		"i",
		"u",
		"e",
		"p",
		"c",
		"b",
		"t",
		"r",
		"z",
		"a"
	], z = [
		"i",
		"c",
		"b",
		"a"
	];
	return writer = function(F, I) {
		I ||= {}, F.version ??= 0, F.name ??= " ", F.media.forEach(function(c) {
			c.payloads ??= "";
		});
		var B = I.outerOrder || R, V = I.innerOrder || z, H = [];
		return B.forEach(function(I) {
			c[I].forEach(function(c) {
				c.name in F && F[c.name] != null ? H.push(L(I, c, F)) : c.push in F && F[c.push] != null && F[c.push].forEach(function(F) {
					H.push(L(I, c, F));
				});
			});
		}), F.media.forEach(function(F) {
			H.push(L("m", c.m[0], F)), V.forEach(function(I) {
				c[I].forEach(function(c) {
					c.name in F && F[c.name] != null ? H.push(L(I, c, F)) : c.push in F && F[c.push] != null && F[c.push].forEach(function(F) {
						H.push(L(I, c, F));
					});
				});
			});
		}), H.join("\r\n") + "\r\n";
	}, writer;
}
var hasRequiredLib;
function requireLib() {
	if (hasRequiredLib) return lib;
	hasRequiredLib = 1;
	var c = requireParser(), F = requireWriter();
	return lib.grammar = requireGrammar(), lib.write = F, lib.parse = c.parse, lib.parseParams = c.parseParams, lib.parseFmtpConfig = c.parseFmtpConfig, lib.parsePayloads = c.parsePayloads, lib.parseRemoteCandidates = c.parseRemoteCandidates, lib.parseImageAttributes = c.parseImageAttributes, lib.parseSimulcastStreamList = c.parseSimulcastStreamList, lib;
}
var libExports = requireLib(), startBitrateMultiplier = .9, maxStartBitrateKbps = 1e3, minTargetBitrateKbps = 300, debounceInterval = 20;
function findTrackCodecPayload(c, F, I) {
	if (c.msid?.includes(F)) return c.rtp.find((c) => c.codec.toUpperCase() === I.toUpperCase())?.payload ?? 0;
}
function computeTrackStartBitrate(c) {
	if (c.maxbr < minTargetBitrateKbps) return;
	let F = Math.round(c.maxbr * startBitrateMultiplier);
	return c.isScreenShare ? F : Math.min(F, maxStartBitrateKbps);
}
function computeConnectionStartBitrate(c, F) {
	let I;
	for (let L of c) if (!(L.type !== "video" || L.direction === "recvonly" || L.direction === "inactive")) for (let c of F) {
		if (!c.cid) continue;
		let F = findTrackCodecPayload(L, c.cid, c.codec);
		if (F === void 0) continue;
		let R = F > 0 ? computeTrackStartBitrate(c) : void 0;
		R !== void 0 && (I === void 0 || R > I) && (I = R);
		break;
	}
	return I;
}
function applyVideoStartBitrate(c, F, I) {
	let L = c.fmtp.find((c) => c.payload === F);
	return L ? L.config.includes("x-google-start-bitrate") || (L.config += `;x-google-start-bitrate=${I}`) : c.fmtp.push({
		payload: F,
		config: `x-google-start-bitrate=${I}`
	}), !0;
}
var PCEvents = {
	NegotiationStarted: "negotiationStarted",
	NegotiationComplete: "negotiationComplete",
	OfferAnswered: "offerAnswered",
	RTPVideoPayloadTypes: "rtpVideoPayloadTypes"
}, PCTransport = class extends eventsExports.EventEmitter {
	get pc() {
		return this._pc ||= this.createPC(), this._pc;
	}
	constructor(c) {
		let F = arguments.length > 1 && arguments[1] !== void 0 ? arguments[1] : {};
		super(), this.log = livekitLogger, this.iceLog = livekitLogger, this.ddExtID = 0, this.latestOfferId = 0, this.answeredOfferId = 0, this.latestAcknowledgedOfferId = 0, this.pendingCandidates = [], this.restartingIce = !1, this.renegotiate = !1, this.trackBitrates = [], this.hasAppliedVideoStartBitrate = !1, this.remoteStereoMids = [], this.remoteNackMids = [], this.negotiate = debounce((c) => __awaiter(this, void 0, void 0, function* () {
			this.emit(PCEvents.NegotiationStarted);
			try {
				yield this.createAndSendOffer();
			} catch (F) {
				if (c) c(F);
				else throw F;
			}
		}), debounceInterval), this.close = () => {
			this._pc &&= (this.log.debug("closing peer connection"), this.pendingInitialOffer = void 0, this._pc.close(), this._pc.onconnectionstatechange = null, this._pc.oniceconnectionstatechange = null, this._pc.onicegatheringstatechange = null, this._pc.ondatachannel = null, this._pc.onnegotiationneeded = null, this._pc.onsignalingstatechange = null, this._pc.onicecandidate = null, this._pc.ondatachannel = null, this._pc.ontrack = null, this._pc.onconnectionstatechange = null, this._pc.oniceconnectionstatechange = null, null);
		}, this.loggerOptions = F, this.log = getLogger(F.loggerName ?? LoggerNames.PCTransport, () => this.logContext), this.iceLog = getLogger(LoggerNames.ICE, () => this.logContext), this.config = c, this._pc = this.createPC(), this.offerLock = new _();
	}
	createPC() {
		let c = new RTCPeerConnection(this.config);
		return c.onicecandidate = (c) => {
			var F;
			c.candidate && (this.iceLog.debug("local ICE candidate gathered", { candidate: c.candidate.candidate }), (F = this.onIceCandidate) == null || F.call(this, c.candidate));
		}, c.onicecandidateerror = (c) => {
			var F;
			this.iceLog.debug("ICE candidate error", { event: c }), (F = this.onIceCandidateError) == null || F.call(this, c);
		}, c.oniceconnectionstatechange = () => {
			var F;
			this.iceLog.debug(`ICE connection state: ${c.iceConnectionState}`), (F = this.onIceConnectionStateChange) == null || F.call(this, c.iceConnectionState);
		}, c.onsignalingstatechange = () => {
			var F;
			this.log.debug(`signaling state: ${c.signalingState}`), (F = this.onSignalingStatechange) == null || F.call(this, c.signalingState);
		}, c.onconnectionstatechange = () => {
			var F;
			this.log.debug(`connection state: ${c.connectionState}`), (F = this.onConnectionStateChange) == null || F.call(this, c.connectionState);
		}, c.ondatachannel = (c) => {
			var F;
			this.log.debug("data channel opened by peer", {
				label: c.channel.label,
				id: c.channel.id
			}), (F = this.onDataChannel) == null || F.call(this, c);
		}, c.ontrack = (c) => {
			var F;
			(F = this.onTrack) == null || F.call(this, c);
		}, c;
	}
	get logContext() {
		var c;
		return Object.assign({}, (c = this.loggerOptions).loggerContextCb?.call(c));
	}
	get isICEConnected() {
		return this._pc !== null && (this.pc.iceConnectionState === "connected" || this.pc.iceConnectionState === "completed");
	}
	addIceCandidate(c) {
		return __awaiter(this, void 0, void 0, function* () {
			if (this.pc.remoteDescription && !this.restartingIce) return this.pc.addIceCandidate(c);
			this.iceLog.debug("queuing remote ICE candidate until remote description applied", { pendingCount: this.pendingCandidates.length + 1 }), this.pendingCandidates.push(c);
		});
	}
	setRemoteDescription(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			if (c.type === "answer" && this.latestOfferId > 0 && F > 0 && F !== this.latestOfferId) return this.log.warn("ignoring answer for old offer", {
				offerId: F,
				latestOfferId: this.latestOfferId
			}), !1;
			if (c.type === "answer") {
				if (isDuplicateAnswer(F, this.answerInFlight, this.answeredOfferId, this._pc?.signalingState, this.pendingInitialOffer !== void 0)) return this.log.warn("ignoring duplicate answer", { offerId: F }), !1;
				this.answerInFlight = F;
			}
			try {
				return yield this.applyRemoteDescription(c, F);
			} finally {
				c.type === "answer" && (this.answerInFlight = void 0);
			}
		});
	}
	applyRemoteDescription(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			let I;
			if (c.type === "offer") {
				let F = extractStereoAndNackAudioFromOffer(c), I = F.stereoMids, L = F.nackMids;
				this.remoteStereoMids = I, this.remoteNackMids = L;
			} else if (c.type === "answer") {
				if (this.pendingInitialOffer && this._pc) {
					let c = this.pendingInitialOffer;
					this.pendingInitialOffer = void 0;
					let F = libExports.parse(c.sdp ?? "");
					F.media.forEach((c) => {
						ensureIPAddrMatchVersion(c);
					}), this.log.debug("setting pending initial offer before processing answer"), yield this.setMungedSDP(c, libExports.write(F));
				}
				let F = libExports.parse(c.sdp ?? "");
				F.media.forEach((c) => {
					let F = getMidString(c.mid);
					c.type === "audio" && this.trackBitrates.some((I) => {
						if (!I.transceiver || F != I.transceiver.mid) return !1;
						let L = 0;
						if (c.rtp.some((c) => c.codec.toUpperCase() === I.codec.toUpperCase() ? (L = c.payload, !0) : !1), L === 0) return !0;
						let R = !1;
						for (let F of c.fmtp) if (F.payload === L) {
							F.config = F.config.split(";").filter((c) => !c.includes("maxaveragebitrate")).join(";"), I.maxbr > 0 && (F.config += `;maxaveragebitrate=${I.maxbr * 1e3}`), R = !0;
							break;
						}
						return R || I.maxbr > 0 && c.fmtp.push({
							payload: L,
							config: `maxaveragebitrate=${I.maxbr * 1e3}`
						}), !0;
					});
				});
				let L = this.getPlaceholderMids();
				L.size > 0 && conformBundledCodecFmtp(F.media, (c) => L.has(getMidString(c.mid))), I = libExports.write(F);
			}
			return yield this.setMungedSDP(c, I, !0), c.type === "answer" && F > 0 && (this.answeredOfferId = F), this.pendingCandidates.length > 0 && this.iceLog.debug("flushing queued ICE candidates", { count: this.pendingCandidates.length }), this.pendingCandidates.forEach((c) => {
				this.pc.addIceCandidate(c);
			}), this.pendingCandidates = [], this.restartingIce = !1, c.type === "answer" && (this.latestAcknowledgedOfferId = F, this.emit(PCEvents.OfferAnswered, F)), this.renegotiate ? (this.renegotiate = !1, yield this.createAndSendOffer()) : c.type === "answer" && (this.emit(PCEvents.NegotiationComplete), c.sdp && libExports.parse(c.sdp).media.forEach((c) => {
				c.type === "video" && this.emit(PCEvents.RTPVideoPayloadTypes, c.rtp);
			})), !0;
		});
	}
	createInitialOffer() {
		return __awaiter(this, void 0, void 0, function* () {
			let c = yield this.offerLock.lock();
			try {
				if (this.pc.signalingState !== "stable") {
					this.log.warn("signaling state is not stable, cannot create initial offer");
					return;
				}
				let c = this.latestOfferId + 1;
				this.latestOfferId = c;
				let F = yield this.pc.createOffer();
				this.pendingInitialOffer = {
					sdp: F.sdp,
					type: F.type
				};
				let I = libExports.parse(F.sdp ?? "");
				return I.media.forEach((c) => {
					ensureIPAddrMatchVersion(c);
				}), F.sdp = libExports.write(I), {
					offer: F,
					offerId: c
				};
			} finally {
				c();
			}
		});
	}
	createAndSendOffer(c) {
		return __awaiter(this, void 0, void 0, function* () {
			let F = yield this.offerLock.lock();
			try {
				if (this.onOffer === void 0) return;
				if (c?.iceRestart && (this.iceLog.debug("restarting ICE"), this.restartingIce = !0), this._pc && (this._pc.signalingState === "have-local-offer" || this.pendingInitialOffer)) {
					let F = this._pc.remoteDescription;
					if (c?.iceRestart && F) yield this._pc.setRemoteDescription(F);
					else if (c?.iceRestart) throw new NegotiationError("ICE restart requested without a remote description, peer connection must be recreated");
					else {
						this.renegotiate = !0, this.log.debug("requesting renegotiation");
						return;
					}
				} else if (!this._pc || this._pc.signalingState === "closed") {
					this.log.warn("could not createOffer with closed peer connection");
					return;
				}
				this.log.debug("starting to negotiate");
				let F = this.latestOfferId + 1;
				this.latestOfferId = F;
				let I = yield this.pc.createOffer(c);
				this.log.debug("original offer", { sdp: I.sdp });
				let L = libExports.parse(I.sdp ?? ""), R = this.hasAppliedVideoStartBitrate ? void 0 : computeConnectionStartBitrate(L.media, this.trackBitrates), z = !1;
				L.media.forEach((c) => {
					ensureIPAddrMatchVersion(c), c.type === "audio" ? ensureAudioNackAndStereo(c, ["all"], []) : c.type === "video" && this.trackBitrates.some((F) => {
						if (!F.cid) return !1;
						let I = findTrackCodecPayload(c, F.cid, F.codec);
						return I === void 0 ? !1 : (I > 0 && (R !== void 0 && (z = applyVideoStartBitrate(c, I, R) || z), isSVCCodec(F.codec) && !isSafari() && (this.ddExtID = ensureVideoDDExtension(c, L, this.ddExtID))), !0);
					});
				});
				let B = this.getPlaceholderMids();
				if (B.size > 0 && conformBundledCodecFmtp(L.media, (c) => B.has(getMidString(c.mid))), this.latestOfferId > F) {
					this.log.warn("latestOfferId mismatch", {
						latestOfferId: this.latestOfferId,
						offerId: F
					});
					return;
				}
				let V = libExports.write(L);
				yield this.setMungedSDP(I, V), z && I.sdp === V && (this.hasAppliedVideoStartBitrate = !0), this.onOffer(I, this.latestOfferId);
			} finally {
				F();
			}
		});
	}
	createAndSetAnswer() {
		return __awaiter(this, void 0, void 0, function* () {
			let c = yield this.pc.createAnswer(), F = libExports.parse(c.sdp ?? "");
			return F.media.forEach((c) => {
				ensureIPAddrMatchVersion(c), c.type === "audio" && ensureAudioNackAndStereo(c, this.remoteStereoMids, this.remoteNackMids);
			}), yield this.setMungedSDP(c, libExports.write(F)), c;
		});
	}
	getPlaceholderMids() {
		return placeholderMidsFromTransceivers(this._pc?.getTransceivers() ?? []);
	}
	createDataChannel(c, F) {
		return this.pc.createDataChannel(c, F);
	}
	addTransceiver(c, F) {
		return this.pc.addTransceiver(c, F);
	}
	addTransceiverOfKind(c, F) {
		return this.pc.addTransceiver(c, F);
	}
	addTrack(c) {
		if (!this._pc) throw new UnexpectedConnectionState("PC closed, cannot add track");
		return this._pc.addTrack(c);
	}
	setTrackCodecBitrate(c) {
		this.trackBitrates.push(c);
	}
	setConfiguration(c) {
		if (!this._pc) throw new UnexpectedConnectionState("PC closed, cannot configure");
		return this._pc?.setConfiguration(c);
	}
	canRemoveTrack() {
		return !!this._pc?.removeTrack;
	}
	removeTrack(c) {
		return this._pc?.removeTrack(c);
	}
	getConnectionState() {
		return this._pc?.connectionState ?? "closed";
	}
	getICEConnectionState() {
		return this._pc?.iceConnectionState ?? "closed";
	}
	getSignallingState() {
		return this._pc?.signalingState ?? "closed";
	}
	getTransceivers() {
		return this._pc?.getTransceivers() ?? [];
	}
	getSenders() {
		return this._pc?.getSenders() ?? [];
	}
	getLocalDescription() {
		return this._pc?.localDescription;
	}
	getRemoteDescription() {
		return this.pc?.remoteDescription;
	}
	getStats() {
		return this._pc?.getStats();
	}
	getMaxMessageSize() {
		return this._pc?.sctp?.maxMessageSize;
	}
	getConnectedAddress() {
		return __awaiter(this, void 0, void 0, function* () {
			if (!this._pc) return;
			let c = "", F = /* @__PURE__ */ new Map(), I = /* @__PURE__ */ new Map();
			if ((yield this._pc.getStats()).forEach((L) => {
				switch (L.type) {
					case "transport":
						c = L.selectedCandidatePairId;
						break;
					case "candidate-pair":
						c === "" && L.selected && (c = L.id), F.set(L.id, L);
						break;
					case "remote-candidate":
						I.set(L.id, `${L.address}:${L.port}`);
						break;
				}
			}), c === "") return;
			let L = F.get(c)?.remoteCandidateId;
			if (L !== void 0) return I.get(L);
		});
	}
	setMungedSDP(c, F, I) {
		return __awaiter(this, void 0, void 0, function* () {
			let L = c.sdp;
			if (F) {
				c.sdp = F;
				try {
					this.log.debug(`setting munged ${I ? "remote" : "local"} description`), I ? yield this.pc.setRemoteDescription(c) : yield this.pc.setLocalDescription(c);
					return;
				} catch (I) {
					this.log.warn(`not able to set ${c.type}, falling back to unmodified sdp`, {
						error: I,
						mungedSdp: F,
						originalSdp: L
					}), c.sdp = L;
				}
			}
			try {
				I ? yield this._pc?.setRemoteDescription(c) : yield this._pc?.setLocalDescription(c);
			} catch (R) {
				let z = "unknown error";
				R instanceof Error ? z = R.message : typeof R == "string" && (z = R);
				let B = {
					error: z,
					sdp: c.sdp
				};
				throw F && F !== L && (B.mungedSdp = F), !I && this.pc.remoteDescription && (B.remoteSdp = this.pc.remoteDescription), this.log.error(`unable to set ${c.type}`, { fields: B }), new NegotiationError(z);
			}
		});
	}
};
function ensureVideoDDExtension(c, F, I) {
	let L = ddExtensionIDFor(F, I);
	return L === void 0 ? I : (c.ext?.some((c) => c.uri === ddExtensionURI) || (c.ext ??= [], c.ext.push({
		value: L,
		uri: ddExtensionURI
	})), L);
}
function ddExtensionIDFor(c, F) {
	let I = mappedExtensionID(c, ddExtensionURI);
	return I === void 0 ? F !== 0 && !usedForOtherURI(c, F, ddExtensionURI) ? F : unusedExtensionID(c) : usedForOtherURI(c, I, ddExtensionURI) ? void 0 : I;
}
function mappedExtensionID(c, F) {
	for (let I of c.media) {
		let c = I.ext?.find((c) => c.uri === F);
		if (c) return c.value;
	}
}
function usedForOtherURI(c, F, I) {
	return c.media.some((c) => c.ext?.some((c) => c.value === F && c.uri !== I));
}
function unusedExtensionID(c) {
	let F = 0;
	return c.media.forEach((c) => {
		var I;
		(I = c.ext) == null || I.forEach((c) => {
			c.value > F && (F = c.value);
		});
	}), F + 1 === 15 ? 16 : F + 1;
}
function fmtpConfigHasParam(c, F) {
	return c.split(";").some((c) => c.trim() === F);
}
function ensureAudioNackAndStereo(c, F, I) {
	let L = getMidString(c.mid), R = 0;
	c.rtp.some((c) => c.codec.toLowerCase() === "opus" ? (R = c.payload, !0) : !1), R > 0 && (c.rtcpFb ||= [], I.includes(L) && !c.rtcpFb.some((c) => c.payload === R && c.type === "nack") && c.rtcpFb.push({
		payload: R,
		type: "nack"
	}), (F.includes(L) || F.length === 1 && F[0] === "all") && c.fmtp.some((c) => c.payload === R ? (fmtpConfigHasParam(c.config, "stereo=1") || (c.config += ";stereo=1"), !0) : !1));
}
function placeholderMidsFromTransceivers(c) {
	let F = /* @__PURE__ */ new Set();
	for (let I of c) I.mid && !I.sender.track && F.add(I.mid);
	return F;
}
function conformBundledCodecFmtp(c, F) {
	let I = /* @__PURE__ */ new Map(), L = /* @__PURE__ */ new Set();
	for (let R of c) {
		let c = F(R);
		for (let F of R.fmtp ?? []) c ? I.has(F.payload) || I.set(F.payload, F.config) : (I.set(F.payload, F.config), L.add(F.payload));
	}
	if (I.size !== 0) {
		for (let L of c) if (F(L)) for (let c of L.fmtp ?? []) {
			let F = I.get(c.payload);
			F !== void 0 && c.config !== F && (c.config = F);
		}
	}
}
function isDuplicateAnswer(c, F, I, L, R) {
	return F === c ? !0 : c > 0 ? c === I : L === "stable" && !R;
}
function extractStereoAndNackAudioFromOffer(c) {
	let F = [], I = [], L = libExports.parse(c.sdp ?? ""), R = 0;
	return L.media.forEach((c) => {
		let L = getMidString(c.mid);
		c.type === "audio" && (c.rtp.some((c) => c.codec.toLowerCase() === "opus" ? (R = c.payload, !0) : !1), c.rtcpFb?.some((c) => c.payload === R && c.type === "nack") && I.push(L), c.fmtp.some((c) => c.payload === R ? (fmtpConfigHasParam(c.config, "sprop-stereo=1") && F.push(L), !0) : !1));
	}), {
		stereoMids: F,
		nackMids: I
	};
}
function ensureIPAddrMatchVersion(c) {
	if (c.connection) {
		let F = c.connection.ip.indexOf(":") >= 0;
		(c.connection.version === 4 && F || c.connection.version === 6 && !F) && (c.connection.ip = "0.0.0.0", c.connection.version = 4);
	}
}
function getMidString(c) {
	return typeof c == "number" ? c.toFixed(0) : c;
}
var defaultVideoCodec = "vp8", publishDefaults = {
	audioPreset: AudioPresets.music,
	dtx: !0,
	red: !0,
	forceStereo: !1,
	simulcast: !0,
	screenShareEncoding: ScreenSharePresets.h1080fps15.encoding,
	stopMicTrackOnMute: !1,
	videoCodec: defaultVideoCodec,
	backupCodec: !0,
	preConnectBuffer: !1
}, audioDefaults = {
	deviceId: { ideal: "default" },
	autoGainControl: !0,
	echoCancellation: !0,
	noiseSuppression: !0,
	voiceIsolation: !0
}, videoDefaults = {
	deviceId: { ideal: "default" },
	resolution: VideoPresets.h720.resolution
}, roomOptionDefaults = {
	adaptiveStream: !1,
	dynacast: !1,
	stopLocalTrackOnUnpublish: !0,
	reconnectPolicy: new DefaultReconnectPolicy(),
	disconnectOnPageLeave: !0,
	webAudioMix: !1,
	singlePeerConnection: !0
}, roomConnectOptionDefaults = {
	autoSubscribe: !0,
	disableIceLite: !1,
	maxRetries: 1,
	peerConnectionTimeout: 15e3,
	websocketTimeout: 15e3
}, PCTransportState;
(function(c) {
	c[c.NEW = 0] = "NEW", c[c.CONNECTING = 1] = "CONNECTING", c[c.CONNECTED = 2] = "CONNECTED", c[c.FAILED = 3] = "FAILED", c[c.CLOSING = 4] = "CLOSING", c[c.CLOSED = 5] = "CLOSED";
})(PCTransportState ||= {});
var PCTransportManager = class {
	get needsPublisher() {
		return this.isPublisherConnectionRequired;
	}
	get needsSubscriber() {
		return this.isSubscriberConnectionRequired;
	}
	get currentState() {
		return this.state;
	}
	get mode() {
		return this._mode;
	}
	constructor(c, F, I) {
		this.peerConnectionTimeout = roomConnectOptionDefaults.peerConnectionTimeout, this.log = livekitLogger, this.iceLog = livekitLogger, this.updateState = () => {
			var c;
			let F = this.state, I = this.requiredTransports.map((c) => c.getConnectionState());
			I.every((c) => c === "connected") ? this.state = PCTransportState.CONNECTED : I.some((c) => c === "failed") ? this.state = PCTransportState.FAILED : I.some((c) => c === "connecting") ? this.state = PCTransportState.CONNECTING : I.every((c) => c === "closed") ? this.state = PCTransportState.CLOSED : I.some((c) => c === "closed") ? this.state = PCTransportState.CLOSING : I.every((c) => c === "new") && (this.state = PCTransportState.NEW), F !== this.state && (this.log.debug(`pc state change: from ${PCTransportState[F]} to ${PCTransportState[this.state]}`), (c = this.onStateChange) == null || c.call(this, this.state, this.publisher.getConnectionState(), this.subscriber?.getConnectionState()));
		}, this.loggerOptions = F, this.log = getLogger(F.loggerName ?? LoggerNames.PCManager, () => this.logContext), this.iceLog = getLogger(LoggerNames.ICE, () => this.logContext), this.isPublisherConnectionRequired = c !== "subscriber-primary", this.isSubscriberConnectionRequired = c === "subscriber-primary", this.publisher = new PCTransport(I, F), this._mode = c, c !== "publisher-only" && (this.subscriber = new PCTransport(I, F), this.subscriber.onConnectionStateChange = this.updateState, this.subscriber.onIceConnectionStateChange = this.updateState, this.subscriber.onSignalingStatechange = this.updateState, this.subscriber.onIceCandidate = (c) => {
			var F;
			(F = this.onIceCandidate) == null || F.call(this, c, SignalTarget.SUBSCRIBER);
		}, this.subscriber.onDataChannel = (c) => {
			var F;
			(F = this.onDataChannel) == null || F.call(this, c);
		}, this.subscriber.onTrack = (c) => {
			var F;
			(F = this.onTrack) == null || F.call(this, c);
		}), this.publisher.onConnectionStateChange = this.updateState, this.publisher.onIceConnectionStateChange = this.updateState, this.publisher.onSignalingStatechange = this.updateState, this.publisher.onIceCandidate = (c) => {
			var F;
			(F = this.onIceCandidate) == null || F.call(this, c, SignalTarget.PUBLISHER);
		}, this.publisher.onTrack = (c) => {
			var F;
			(F = this.onTrack) == null || F.call(this, c);
		}, this.publisher.onOffer = (c, F) => {
			var I;
			(I = this.onPublisherOffer) == null || I.call(this, c, F);
		}, this.state = PCTransportState.NEW, this.connectionLock = new _(), this.remoteOfferLock = new _();
	}
	get logContext() {
		var c;
		return Object.assign({}, (c = this.loggerOptions).loggerContextCb?.call(c));
	}
	requirePublisher() {
		this.isPublisherConnectionRequired = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : !0, this.updateState();
	}
	createAndSendPublisherOffer(c) {
		return this.publisher.createAndSendOffer(c);
	}
	setPublisherAnswer(c, F) {
		return this.publisher.setRemoteDescription(c, F);
	}
	removeTrack(c) {
		return this.publisher.removeTrack(c);
	}
	close() {
		return __awaiter(this, void 0, void 0, function* () {
			if (this.publisher && this.publisher.getSignallingState() !== "closed") {
				let c = this.publisher;
				for (let F of c.getSenders()) try {
					c.canRemoveTrack() && c.removeTrack(F);
				} catch (c) {
					this.log.warn("could not removeTrack", { error: c });
				}
			}
			yield Promise.all([this.publisher.close(), this.subscriber?.close()]), this.updateState();
		});
	}
	triggerIceRestart() {
		return __awaiter(this, void 0, void 0, function* () {
			this.iceLog.warn("triggering ICE restart"), this.needsPublisher && (yield this.createAndSendPublisherOffer({ iceRestart: !0 }));
		});
	}
	addIceCandidate(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			this.iceLog.debug("adding remote ICE candidate", {
				target: F,
				candidate: c
			}), F === SignalTarget.PUBLISHER ? yield this.publisher.addIceCandidate(c) : yield this.subscriber?.addIceCandidate(c);
		});
	}
	createSubscriberAnswerFromOffer(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			this.log.debug("received server offer", {
				RTCSdpType: c.type,
				sdp: c.sdp,
				signalingState: this.subscriber?.getSignallingState().toString()
			});
			let I = yield this.remoteOfferLock.lock();
			try {
				return (yield this.subscriber?.setRemoteDescription(c, F)) ? yield this.subscriber?.createAndSetAnswer() : void 0;
			} finally {
				I();
			}
		});
	}
	updateConfiguration(c, F) {
		var I;
		this.log.debug("updating rtc configuration", { iceRestart: F }), this.publisher.setConfiguration(c), (I = this.subscriber) == null || I.setConfiguration(c), F && this.triggerIceRestart();
	}
	ensurePCTransportConnection(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			let I = yield this.connectionLock.lock();
			try {
				this.isPublisherConnectionRequired && this.publisher.getConnectionState() !== "connected" && this.publisher.getConnectionState() !== "connecting" && (this.log.debug("negotiation required, start negotiating"), this.publisher.negotiate().catch((c) => {
					this.log.error(c);
				})), yield Promise.all(this.requiredTransports?.map((I) => this.ensureTransportConnected(I, c, F)));
			} finally {
				I();
			}
		});
	}
	negotiate(c) {
		return __awaiter(this, void 0, void 0, function* () {
			return new TypedPromise((F, I) => {
				let L = this.publisher.latestOfferId;
				if (this.publisher.latestAcknowledgedOfferId > L) {
					this.log.debug("negotiation already handled in more recent acknowledged offer", this.logContext), F();
					return;
				}
				let R = !1, z = () => {
					R || (R = !0, clearTimeout(H), this.publisher.off(PCEvents.OfferAnswered, B), c.signal.removeEventListener("abort", V));
				}, B = (c) => {
					c > L && (z(), F());
				}, V = () => {
					z(), I(new NegotiationError("negotiation aborted"));
				}, H = setTimeout(() => {
					z(), I(new NegotiationError("negotiation timed out"));
				}, this.peerConnectionTimeout);
				c.signal.addEventListener("abort", V), this.publisher.on(PCEvents.OfferAnswered, B), this.publisher.negotiate((c) => {
					z(), c instanceof Error ? I(c) : I(Error(String(c)));
				});
			});
		});
	}
	addPublisherTransceiver(c, F) {
		return this.publisher.addTransceiver(c, F);
	}
	addPublisherTransceiverOfKind(c, F) {
		return this.publisher.addTransceiverOfKind(c, F);
	}
	getMidForReceiver(c) {
		return (this.subscriber ? this.subscriber.getTransceivers() : this.publisher.getTransceivers()).find((F) => F.receiver === c)?.mid;
	}
	getMaxPublisherMessageSize() {
		return this.publisher.getMaxMessageSize();
	}
	addPublisherTrack(c) {
		return this.publisher.addTrack(c);
	}
	createPublisherDataChannel(c, F) {
		return this.publisher.createDataChannel(c, F);
	}
	getConnectedAddress(c) {
		return c === SignalTarget.PUBLISHER || c === SignalTarget.SUBSCRIBER ? this.publisher.getConnectedAddress() : this.requiredTransports[0].getConnectedAddress();
	}
	get requiredTransports() {
		let c = [];
		return this.isPublisherConnectionRequired && c.push(this.publisher), this.isSubscriberConnectionRequired && this.subscriber && c.push(this.subscriber), c;
	}
	ensureTransportConnected(c, F) {
		return __awaiter(this, arguments, void 0, function(c, F) {
			var I = this;
			let L = arguments.length > 2 && arguments[2] !== void 0 ? arguments[2] : this.peerConnectionTimeout;
			return function* () {
				if (c.getConnectionState() !== "connected") return new Promise((c, R) => __awaiter(I, void 0, void 0, function* () {
					let I = () => {
						this.log.warn("abort transport connection"), CriticalTimers.clearTimeout(z), R(ConnectionError.cancelled("room connection has been cancelled"));
					};
					F?.signal.aborted && I(), F?.signal.addEventListener("abort", I);
					let z = CriticalTimers.setTimeout(() => {
						F?.signal.removeEventListener("abort", I), R(ConnectionError.internal("could not establish pc connection"));
					}, L);
					for (; this.state !== PCTransportState.CONNECTED;) if (yield sleep(50), F?.signal.aborted) {
						R(ConnectionError.cancelled("room connection has been cancelled"));
						return;
					}
					CriticalTimers.clearTimeout(z), F?.signal.removeEventListener("abort", I), c();
				}));
			}();
		});
	}
}, FlowControlledDataChannel = class {
	constructor(c) {
		this.bufferStatusLow = !0, this.headroomLock = new _(), this.waiterAbortController = new AbortController(), this.kind = c.kind, this.lowWaterMark = c.lowWaterMark, this.highWaterMark = c.highWaterMark, this.isEngineClosed = c.isEngineClosed, this.onBufferStatusChanged = c.onBufferStatusChanged;
	}
	get channelHandle() {
		return this.handle;
	}
	attach(c) {
		this.handle && this.handle !== c && this.invalidateWaiters("data channel replaced"), this.handle = c;
	}
	detach() {
		let c = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : "data channel torn down";
		this.handle && this.invalidateWaiters(c), this.handle = void 0;
	}
	getChannel() {
		return this.handle;
	}
	isBelowHighWaterMark(c) {
		return c.bufferedAmount <= this.highWaterMark;
	}
	isBelowLowWaterMark(c) {
		return c.bufferedAmount <= c.bufferedAmountLowThreshold;
	}
	lockHeadroom() {
		return this.headroomLock.lock();
	}
	waitForHeadroomWithLock() {
		return __awaiter(this, void 0, void 0, function* () {
			let c = yield this.lockHeadroom();
			try {
				yield this.waitForHeadroomWithoutLock();
			} finally {
				c();
			}
		});
	}
	waitForHeadroomWithoutLock() {
		return __awaiter(this, void 0, void 0, function* () {
			if (this.isEngineClosed()) throw new UnexpectedConnectionState("engine closed");
			let c = this.getChannel();
			if (!c) throw new UnexpectedConnectionState(`DataChannel not found, kind: ${this.kind}`);
			if (this.isBelowHighWaterMark(c)) return;
			let F = this.waiterAbortController.signal;
			yield new TypedPromise((I, L) => {
				let R = () => {
					V(), I();
				}, z = () => {
					V(), L(new UnexpectedConnectionState(`DataChannel ${this.kind} closed while draining the buffer`));
				}, B = () => {
					V(), L(new UnexpectedConnectionState(`DataChannel ${this.kind} was replaced or torn down while waiting for headroom`));
				}, V = () => {
					c.removeEventListener("bufferedamountlow", R), c.removeEventListener("close", z), F.removeEventListener("abort", B);
				};
				if (F.aborted) {
					B();
					return;
				}
				c.addEventListener("bufferedamountlow", R), c.addEventListener("close", z), F.addEventListener("abort", B);
			});
		});
	}
	invalidateWaiters(c) {
		this.waiterAbortController.abort(c), this.waiterAbortController = new AbortController();
	}
	refreshBufferStatus() {
		var c;
		let F = this.getChannel();
		if (!F) return;
		let I = this.isBelowLowWaterMark(F);
		I !== this.bufferStatusLow && (this.bufferStatusLow = I, (c = this.onBufferStatusChanged) == null || c.call(this, I));
	}
}, LossyDataChannel = class extends FlowControlledDataChannel {
	constructor(c) {
		super(c), this.statCurrentBytes = 0, this.statByterate = 0, this.dropCount = 0, this.bufferFullBehavior = c.bufferFullBehavior, this.shouldSkipSends = c.shouldSkipSends;
	}
	send(c) {
		return __awaiter(this, void 0, void 0, function* () {
			let F = this.getChannel();
			if (F) {
				switch (this.bufferFullBehavior) {
					case "wait":
						this.isBelowHighWaterMark(F) || (yield this.waitForHeadroomWithLock());
						break;
					case "drop": if (!this.isBelowLowWaterMark(F)) {
						this.dropCount += 1, this.dropCount % 100 == 0 && livekitLogger.warn(`dropping lossy data channel messages, total dropped: ${this.dropCount}`);
						return;
					}
				}
				if (this.statCurrentBytes += c.byteLength, !this.shouldSkipSends()) try {
					F.send(c), this.refreshBufferStatus();
				} catch (c) {
					if (c instanceof TypeError) livekitLogger.error(c);
					else throw c;
				}
			}
		});
	}
	startThresholdTuning() {
		this.stopThresholdTuning(), this.statInterval = CriticalTimers.setInterval(() => {
			this.statByterate = this.statCurrentBytes, this.statCurrentBytes = 0;
			let c = this.getChannel();
			if (c) {
				let F = this.statByterate / 10;
				c.bufferedAmountLowThreshold = Math.min(Math.max(F, this.lowWaterMark), this.highWaterMark);
			}
		}, 1e3);
	}
	stopThresholdTuning() {
		this.statByterate = 0, this.statCurrentBytes = 0, this.statInterval &&= (CriticalTimers.clearInterval(this.statInterval), void 0), this.dropCount = 0;
	}
}, DataPacketBuffer = class {
	constructor() {
		this.buffer = [], this._totalSize = 0, this._sentSize = 0;
	}
	push(c) {
		this.buffer.push(c), this._totalSize += c.data.byteLength, c.sent && (this._sentSize += c.data.byteLength);
	}
	pop() {
		let c = this.buffer.shift();
		return c && (this._totalSize -= c.data.byteLength, c.sent && (this._sentSize -= c.data.byteLength)), c;
	}
	getAll() {
		return this.buffer.slice();
	}
	getUnsent() {
		return this.buffer.filter((c) => !c.sent);
	}
	markSent(c) {
		c.sent || (c.sent = !0, this._sentSize += c.data.byteLength);
	}
	markAllUnsent() {
		for (let c of this.buffer) c.sent = !1;
		this._sentSize = 0;
	}
	popToSequence(c) {
		for (; this.buffer.length > 0 && this.buffer[0].sequence <= c;) this.pop();
	}
	alignBufferedAmount(c) {
		for (; this.buffer.length > 0;) {
			let F = this.buffer[0];
			if (!F.sent || this._sentSize - F.data.byteLength <= c) break;
			this.pop();
		}
	}
	get length() {
		return this.buffer.length;
	}
}, ReliableDataChannel = class extends FlowControlledDataChannel {
	constructor(c) {
		super(c), this.messageBuffer = new DataPacketBuffer(), this.sequence = 1, this.isDeferringSends = c.isDeferringSends;
	}
	nextSequence() {
		let c = this.sequence;
		return this.sequence += 1, c;
	}
	send(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			if (this.isDeferringSends()) {
				this.messageBuffer.push({
					data: c,
					sequence: F,
					sent: !1
				});
				return;
			}
			let I = this.getChannel();
			if (I) {
				try {
					yield this.waitForHeadroomWithLock();
				} catch (I) {
					if (this.isEngineClosed()) throw I;
					this.messageBuffer.push({
						data: c,
						sequence: F,
						sent: !1
					});
					return;
				}
				if (this.isDeferringSends()) {
					this.messageBuffer.push({
						data: c,
						sequence: F,
						sent: !1
					});
					return;
				}
				this.messageBuffer.push({
					data: c,
					sequence: F,
					sent: !0
				}), I.send(c), this.refreshBufferStatus();
			}
		});
	}
	replay(c) {
		return __awaiter(this, void 0, void 0, function* () {
			let F = this.getChannel();
			if (!F) return;
			this.messageBuffer.popToSequence(c);
			let I = yield this.lockHeadroom();
			try {
				this.messageBuffer.markAllUnsent();
				for (let c = this.messageBuffer.getUnsent(); c.length > 0; c = this.messageBuffer.getUnsent()) for (let I of c) yield this.waitForHeadroomWithoutLock(), F.send(I.data), this.messageBuffer.markSent(I);
			} finally {
				I();
			}
			this.refreshBufferStatus();
		});
	}
	refreshBufferStatus() {
		let c = this.channelHandle;
		c && this.messageBuffer.alignBufferedAmount(c.bufferedAmount), super.refreshBufferStatus();
	}
	reset() {
		this.messageBuffer = new DataPacketBuffer(), this.sequence = 1;
	}
}, DataChannelKind;
(function(c) {
	c[c.RELIABLE = 0] = "RELIABLE", c[c.LOSSY = 1] = "LOSSY", c[c.DATA_TRACK_LOSSY = 2] = "DATA_TRACK_LOSSY";
})(DataChannelKind ||= {});
var reliableDataChannelWaterMarkLow = 64 * 1024, reliableDataChannelWaterMarkHigh = 1024 * 1024, lossyDataChannelWaterMarkLow = 8 * 1024, lossyDataChannelWaterMarkHigh = 256 * 1024;
function dataChannelLowWaterMark(c) {
	return c === DataChannelKind.RELIABLE ? reliableDataChannelWaterMarkLow : lossyDataChannelWaterMarkLow;
}
function dataChannelHighWaterMark(c) {
	return c === DataChannelKind.RELIABLE ? reliableDataChannelWaterMarkHigh : lossyDataChannelWaterMarkHigh;
}
var lossyDataChannelLabel = "_lossy", reliableDataChannelLabel = "_reliable", dataTrackDataChannelLabel = "_data_track", DataChannelManager = class {
	constructor(c) {
		this.opts = c;
		let F = (F) => ({
			kind: F,
			lowWaterMark: dataChannelLowWaterMark(F),
			highWaterMark: dataChannelHighWaterMark(F),
			isEngineClosed: c.isEngineClosed,
			onBufferStatusChanged: (I) => c.onBufferStatusChanged(F, I)
		});
		this.reliable = new ReliableDataChannel(Object.assign(Object.assign({}, F(DataChannelKind.RELIABLE)), { isDeferringSends: c.isReconnecting })), this.lossy = new LossyDataChannel(Object.assign(Object.assign({}, F(DataChannelKind.LOSSY)), {
			bufferFullBehavior: "drop",
			shouldSkipSends: c.isReconnecting
		})), this.dataTrack = new LossyDataChannel(Object.assign(Object.assign({}, F(DataChannelKind.DATA_TRACK_LOSSY)), {
			bufferFullBehavior: "wait",
			shouldSkipSends: c.isReconnecting
		}));
	}
	channelFor(c) {
		switch (c) {
			case DataChannelKind.RELIABLE: return this.reliable;
			case DataChannelKind.LOSSY: return this.lossy;
			case DataChannelKind.DATA_TRACK_LOSSY: return this.dataTrack;
		}
	}
	getHandle(c) {
		if (!(arguments.length > 1 && arguments[1] !== void 0 && arguments[1])) return this.channelFor(c).channelHandle;
		switch (c) {
			case DataChannelKind.RELIABLE: return this.reliableSub;
			case DataChannelKind.LOSSY: return this.lossySub;
			case DataChannelKind.DATA_TRACK_LOSSY: return this.dataTrackSub;
		}
	}
	get hasPublisherChannels() {
		return !!(this.reliable.channelHandle || this.lossy.channelHandle || this.dataTrack.channelHandle);
	}
	createPublisherChannels(c) {
		for (let c of [
			this.lossy,
			this.reliable,
			this.dataTrack
		]) {
			let F = c.channelHandle;
			F && (F.onmessage = null, F.onerror = null, F.onclose = null);
		}
		let F = (c, F, I) => {
			F.onmessage = I, F.onerror = this.opts.onDataError, F.onclose = () => this.opts.onChannelClose(c.kind), F.bufferedAmountLowThreshold = c.lowWaterMark, F.onbufferedamountlow = () => c.refreshBufferStatus(), c.attach(F);
		};
		F(this.lossy, c.createPublisherDataChannel(lossyDataChannelLabel, {
			ordered: !1,
			maxRetransmits: 0
		}), this.opts.onDataMessage), F(this.reliable, c.createPublisherDataChannel(reliableDataChannelLabel, { ordered: !0 }), this.opts.onDataMessage), F(this.dataTrack, c.createPublisherDataChannel(dataTrackDataChannelLabel, {
			ordered: !1,
			maxRetransmits: 0
		}), this.opts.onDataTrackMessage), this.lossy.startThresholdTuning();
	}
	adoptSubscriberChannel(c) {
		let F;
		if (c.label === reliableDataChannelLabel) this.reliableSub = c, F = this.opts.onDataMessage;
		else if (c.label === lossyDataChannelLabel) this.lossySub = c, F = this.opts.onDataMessage;
		else if (c.label === dataTrackDataChannelLabel) this.dataTrackSub = c, F = this.opts.onDataTrackMessage;
		else return !1;
		return c.onmessage = F, !0;
	}
	teardown() {
		let c = (c) => {
			c && (c.onbufferedamountlow = null, c.onclose = null, c.onclosing = null, c.onerror = null, c.onmessage = null, c.onopen = null, c.close());
		};
		for (let F of [
			this.lossy,
			this.reliable,
			this.dataTrack
		]) {
			let I = F.channelHandle;
			F.detach("peer connections cleaned up"), c(I);
		}
		c(this.lossySub), c(this.reliableSub), c(this.dataTrackSub), this.lossySub = void 0, this.reliableSub = void 0, this.dataTrackSub = void 0, this.reliable.reset();
	}
}, isMediaRecorderAvailable = typeof MediaRecorder < "u", RecorderBase = isMediaRecorderAvailable ? MediaRecorder : class {
	constructor() {
		throw Error("MediaRecorder is not available in this environment");
	}
}, LocalTrackRecorder = class extends RecorderBase {
	constructor(c, F) {
		if (!isMediaRecorderAvailable) throw Error("MediaRecorder is not available in this environment");
		super(new MediaStream([c.mediaStreamTrack]), F);
		let I, L, R = () => L === void 0, z = () => {
			this.removeEventListener("dataavailable", I), this.removeEventListener("stop", z), this.removeEventListener("error", B), L?.close(), L = void 0;
		}, B = (c) => {
			L?.error(c), this.removeEventListener("dataavailable", I), this.removeEventListener("stop", z), this.removeEventListener("error", B), L = void 0;
		};
		this.byteStream = new ReadableStream({
			start: (c) => {
				L = c, I = (F) => __awaiter(this, void 0, void 0, function* () {
					let I;
					if (F.data.arrayBuffer) {
						let c = yield F.data.arrayBuffer();
						I = new Uint8Array(c);
					} else if (F.data.byteArray) I = F.data.byteArray;
					else throw Error("no data available!");
					R() || c.enqueue(I);
				}), this.addEventListener("dataavailable", I);
			},
			cancel: () => {
				z();
			}
		}), this.addEventListener("stop", z), this.addEventListener("error", B);
	}
};
function isRecordingSupported() {
	return isMediaRecorderAvailable;
}
var DEFAULT_DIMENSIONS_TIMEOUT = 1e3, PRE_CONNECT_BUFFER_TIMEOUT = 1e4, LocalTrack = class extends Track {
	get sender() {
		return this._sender;
	}
	set sender(c) {
		this._sender = c;
	}
	get constraints() {
		return this._constraints;
	}
	get hasPreConnectBuffer() {
		return !!this.localTrackRecorder;
	}
	constructor(c, F, I) {
		let L = arguments.length > 3 && arguments[3] !== void 0 ? arguments[3] : !1, z = arguments.length > 4 ? arguments[4] : void 0;
		super(c, F, z), this.manuallyStopped = !1, this.pendingDeviceChange = !1, this._isUpstreamPaused = !1, this.handleTrackMuteEvent = () => this.debouncedTrackMuteHandler().catch(() => this.log.debug("track mute bounce got cancelled by an unmute event", this.logContext)), this.debouncedTrackMuteHandler = debounce(() => __awaiter(this, void 0, void 0, function* () {
			yield this.pauseUpstream();
		}), 5e3), this.handleTrackUnmuteEvent = () => __awaiter(this, void 0, void 0, function* () {
			this.debouncedTrackMuteHandler.cancel("unmute"), yield this.resumeUpstream();
		}), this.handleEnded = () => {
			this.isInBackground && (this.reacquireTrack = !0), this._mediaStreamTrack.removeEventListener("mute", this.handleTrackMuteEvent), this._mediaStreamTrack.removeEventListener("unmute", this.handleTrackUnmuteEvent), this.emit(TrackEvent.Ended, this);
		}, this.reacquireTrack = !1, this.providedByUser = L, this.muteLock = new _(), this.pauseUpstreamLock = new _(), this.trackChangeLock = new _(), this.trackChangeLock.lock().then((F) => __awaiter(this, void 0, void 0, function* () {
			try {
				yield this.setMediaStreamTrack(c, !0);
			} finally {
				F();
			}
		})), this._constraints = c.getConstraints(), I && (this._constraints = I);
	}
	get id() {
		return this._mediaStreamTrack.id;
	}
	get dimensions() {
		if (this.kind !== Track.Kind.Video) return;
		let c = this._mediaStreamTrack.getSettings(), F = c.width, I = c.height;
		if (F && I) return {
			width: F,
			height: I
		};
	}
	get isUpstreamPaused() {
		return this._isUpstreamPaused;
	}
	get isUserProvided() {
		return this.providedByUser;
	}
	get mediaStreamTrack() {
		return this.processor?.processedTrack ?? this._mediaStreamTrack;
	}
	get isLocal() {
		return !0;
	}
	getSourceTrackSettings() {
		return this._mediaStreamTrack.getSettings();
	}
	setMediaStreamTrack(c, F, I) {
		return __awaiter(this, void 0, void 0, function* () {
			if (c === this._mediaStreamTrack && !F) return;
			this._mediaStreamTrack && (this.attachedElements.forEach((c) => {
				detachTrack(this._mediaStreamTrack, c);
			}), this.debouncedTrackMuteHandler.cancel("new-track"), this._mediaStreamTrack.removeEventListener("ended", this.handleEnded), this._mediaStreamTrack.removeEventListener("mute", this.handleTrackMuteEvent), this._mediaStreamTrack.removeEventListener("unmute", this.handleTrackUnmuteEvent)), this.mediaStream = new MediaStream([c]), c && (c.addEventListener("ended", this.handleEnded), c.addEventListener("mute", this.handleTrackMuteEvent), c.addEventListener("unmute", this.handleTrackUnmuteEvent), this._constraints = c.getConstraints());
			let L;
			if (this.processor && c) {
				if (this.log.debug("restarting processor", this.logContext), this.kind === "unknown") throw TypeError("cannot set processor on track of unknown kind");
				this.processorElement && (attachToElement(c, this.processorElement), this.processorElement.muted = !0), yield this.processor.restart({
					track: c,
					kind: this.kind,
					element: this.processorElement,
					localTrack: this
				}), L = this.processor.processedTrack;
			}
			this.sender && this.sender.transport?.state !== "closed" && (yield this.sender.replaceTrack(L ?? c)), !this.providedByUser && this._mediaStreamTrack !== c && this._mediaStreamTrack.stop(), this._mediaStreamTrack = c, c && (this._mediaStreamTrack.enabled = I ? !0 : !this.isMuted, yield this.resumeUpstream(), this.attachedElements.forEach((F) => {
				attachToElement(L ?? c, F);
			}));
		});
	}
	waitForDimensions() {
		return __awaiter(this, arguments, void 0, function() {
			var c = this;
			let F = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : DEFAULT_DIMENSIONS_TIMEOUT;
			return function* () {
				if (c.kind === Track.Kind.Audio) throw Error("cannot get dimensions for audio tracks");
				let I = Date.now();
				for (isAppleMobile() && (yield waitForFirstVideoFrame(c._mediaStreamTrack, F, c.attachedElements));;) {
					let L = c.dimensions;
					if (L) return L;
					if (Date.now() - I >= F) break;
					yield sleep(50);
				}
				throw new TrackInvalidError("unable to get track dimensions after timeout");
			}();
		});
	}
	setDeviceId(c) {
		return __awaiter(this, void 0, void 0, function* () {
			return this._constraints.deviceId === c && this._mediaStreamTrack.getSettings().deviceId === unwrapConstraint(c) ? !0 : (this._constraints.deviceId = c, this.isMuted ? (this.pendingDeviceChange = !0, !0) : (yield this.restartTrack(), unwrapConstraint(c) === this._mediaStreamTrack.getSettings().deviceId));
		});
	}
	getDeviceId() {
		return __awaiter(this, arguments, void 0, function() {
			var c = this;
			let F = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : !0;
			return function* () {
				if (c.source === Track.Source.ScreenShare) return;
				let I = c._mediaStreamTrack.getSettings(), L = I.deviceId, R = I.groupId, z = c.kind === Track.Kind.Audio ? "audioinput" : "videoinput";
				return F ? DeviceManager.getInstance().normalizeDeviceId(z, L, R) : L;
			}();
		});
	}
	mute() {
		return __awaiter(this, void 0, void 0, function* () {
			return this.setTrackMuted(!0), this;
		});
	}
	unmute() {
		return __awaiter(this, void 0, void 0, function* () {
			return this.setTrackMuted(!1), this;
		});
	}
	replaceTrack(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			let I = yield this.trackChangeLock.lock();
			try {
				if (!this.sender) throw new TrackInvalidError("unable to replace an unpublished track");
				let I, L;
				typeof F == "boolean" ? I = F : F !== void 0 && (I = F.userProvidedTrack, L = F.stopProcessor), this.providedByUser = I ?? !0, this.log.debug("replace MediaStreamTrack", this.logContext), yield this.setMediaStreamTrack(c), L && this.processor && (yield this.internalStopProcessor());
			} finally {
				I();
			}
			return yield this.onSenderTrackSwapped(), this;
		});
	}
	onSenderTrackSwapped() {
		return __awaiter(this, void 0, void 0, function* () {});
	}
	restart(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			this.manuallyStopped = !1;
			let I = yield this.trackChangeLock.lock();
			try {
				c ||= this._constraints;
				let I = c, L = I.deviceId, R = I.facingMode, z = __rest(c, ["deviceId", "facingMode"]);
				this.log.debug("restarting track with constraints", Object.assign(Object.assign({}, this.logContext), { constraints: c }));
				let B = {
					audio: !1,
					video: !1
				};
				this.kind === Track.Kind.Video ? B.video = L || R ? {
					deviceId: L,
					facingMode: R
				} : !0 : B.audio = L ? Object.assign({ deviceId: L }, z) : !0, this.attachedElements.forEach((c) => {
					detachTrack(this.mediaStreamTrack, c);
				}), this._mediaStreamTrack.removeEventListener("ended", this.handleEnded), this._mediaStreamTrack.stop();
				let V = (yield navigator.mediaDevices.getUserMedia(B)).getTracks()[0];
				return this.kind === Track.Kind.Video && (yield V.applyConstraints(z)), V.addEventListener("ended", this.handleEnded), this.log.debug("re-acquired MediaStreamTrack", this.logContext), yield this.setMediaStreamTrack(V, !1, F), this._constraints = c, this.pendingDeviceChange = !1, this.emit(TrackEvent.Restarted, this), this.manuallyStopped && (this.log.warn("track was stopped during a restart, stopping restarted track", this.logContext), this.stop()), this;
			} finally {
				I();
			}
		});
	}
	setTrackMuted(c) {
		this.log.debug(`setting ${this.kind} track ${c ? "muted" : "unmuted"}`, this.logContext), !(this.isMuted === c && this._mediaStreamTrack.enabled !== c) && (this.isMuted = c, this._mediaStreamTrack.enabled = !c, this.emit(c ? TrackEvent.Muted : TrackEvent.Unmuted, this));
	}
	get needsReAcquisition() {
		return this._mediaStreamTrack.readyState !== "live" || this._mediaStreamTrack.muted || !this._mediaStreamTrack.enabled || this.reacquireTrack;
	}
	handleAppVisibilityChanged() {
		let c = Object.create(null, { handleAppVisibilityChanged: { get: () => super.handleAppVisibilityChanged } });
		return __awaiter(this, void 0, void 0, function* () {
			yield c.handleAppVisibilityChanged.call(this), isMobile() && (this.log.debug(`visibility changed, is in Background: ${this.isInBackground}`, this.logContext), !this.isInBackground && this.needsReAcquisition && !this.isUserProvided && !this.isMuted && (this.log.debug(`track needs to be reacquired, restarting ${this.source}`, this.logContext), yield this.restart(), this.reacquireTrack = !1));
		});
	}
	stop() {
		var c;
		this.manuallyStopped = !0, super.stop(), this._mediaStreamTrack.removeEventListener("ended", this.handleEnded), this._mediaStreamTrack.removeEventListener("mute", this.handleTrackMuteEvent), this._mediaStreamTrack.removeEventListener("unmute", this.handleTrackUnmuteEvent), (c = this.processor) == null || c.destroy(), this.processor = void 0;
	}
	pauseUpstream() {
		return __awaiter(this, void 0, void 0, function* () {
			let c = yield this.pauseUpstreamLock.lock();
			try {
				if (this._isUpstreamPaused === !0) return;
				if (!this.sender) {
					this.log.warn("unable to pause upstream for an unpublished track", this.logContext);
					return;
				}
				this._isUpstreamPaused = !0, this.emit(TrackEvent.UpstreamPaused, this);
				let c = getBrowser();
				if (c?.name === "Safari" && compareVersions(c.version, "12.0") < 0) throw new DeviceUnsupportedError("pauseUpstream is not supported on Safari < 12.");
				this.sender.transport?.state !== "closed" && (yield this.sender.replaceTrack(null));
			} finally {
				c();
			}
		});
	}
	resumeUpstream() {
		return __awaiter(this, void 0, void 0, function* () {
			let c = yield this.pauseUpstreamLock.lock();
			try {
				if (this._isUpstreamPaused === !1) return;
				if (!this.sender) {
					this.log.warn("unable to resume upstream for an unpublished track", this.logContext);
					return;
				}
				this._isUpstreamPaused = !1, this.emit(TrackEvent.UpstreamResumed, this), this.sender.transport?.state !== "closed" && (yield this.sender.replaceTrack(this.mediaStreamTrack));
			} finally {
				c();
			}
		});
	}
	getRTCStatsReport() {
		return __awaiter(this, void 0, void 0, function* () {
			if (this.sender?.getStats) return yield this.sender.getStats();
		});
	}
	setProcessor(c) {
		return __awaiter(this, arguments, void 0, function(c) {
			var F = this;
			let I = arguments.length > 1 && arguments[1] !== void 0 ? arguments[1] : !0;
			return function* () {
				let L = yield F.trackChangeLock.lock();
				try {
					F.log.debug("setting up processor", F.logContext);
					let L = document.createElement(F.kind), R = {
						kind: F.kind,
						track: F._mediaStreamTrack,
						element: L,
						audioContext: F.audioContext,
						localTrack: F
					};
					if (yield c.init(R), F.log.debug("processor initialized", F.logContext), F.processor && (yield F.internalStopProcessor()), F.kind === "unknown") throw TypeError("cannot set processor on track of unknown kind");
					if (attachToElement(F._mediaStreamTrack, L), L.muted = !0, L.play().catch((c) => {
						c instanceof DOMException && c.name === "AbortError" ? (F.log.warn("failed to play processor element, retrying", Object.assign(Object.assign({}, F.logContext), { error: c })), setTimeout(() => {
							L.play().catch((c) => {
								F.log.error("failed to play processor element", Object.assign(Object.assign({}, F.logContext), { err: c }));
							});
						}, 100)) : F.log.error("failed to play processor element", Object.assign(Object.assign({}, F.logContext), { error: c }));
					}), F.processor = c, F.processorElement = L, F.processor.processedTrack) {
						for (let c of F.attachedElements) c !== F.processorElement && I && (detachTrack(F._mediaStreamTrack, c), attachToElement(F.processor.processedTrack, c));
						yield F.sender?.replaceTrack(F.processor.processedTrack);
					}
					F.emit(TrackEvent.TrackProcessorUpdate, F.processor);
				} finally {
					L();
				}
				yield F.onSenderTrackSwapped();
			}();
		});
	}
	getProcessor() {
		return this.processor;
	}
	stopProcessor() {
		return __awaiter(this, arguments, void 0, function() {
			var c = this;
			let F = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : !0;
			return function* () {
				let I = yield c.trackChangeLock.lock();
				try {
					yield c.internalStopProcessor(F);
				} finally {
					I();
				}
				yield c.onSenderTrackSwapped();
			}();
		});
	}
	internalStopProcessor() {
		return __awaiter(this, arguments, void 0, function() {
			var c = this;
			let F = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : !0;
			return function* () {
				var I, L;
				c.processor && (c.log.debug("stopping processor", c.logContext), (I = c.processor.processedTrack) == null || I.stop(), yield c.processor.destroy(), c.processor = void 0, F || ((L = c.processorElement) == null || L.remove(), c.processorElement = void 0), yield c._mediaStreamTrack.applyConstraints(c._constraints), yield c.setMediaStreamTrack(c._mediaStreamTrack, !0), c.emit(TrackEvent.TrackProcessorUpdate));
			}();
		});
	}
	startPreConnectBuffer() {
		let c = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : 100;
		if (!isRecordingSupported()) {
			this.log.warn("MediaRecorder is not available, cannot start preconnect buffer", this.logContext);
			return;
		}
		if (this.localTrackRecorder) {
			this.log.warn("preconnect buffer already started");
			return;
		} else {
			let c = "audio/webm;codecs=opus";
			MediaRecorder.isTypeSupported(c) || (c = "video/mp4"), this.localTrackRecorder = new LocalTrackRecorder(this, { mimeType: c });
		}
		this.localTrackRecorder.start(c), this.autoStopPreConnectBuffer = setTimeout(() => {
			this.log.warn("preconnect buffer timed out, stopping recording automatically", this.logContext), this.stopPreConnectBuffer();
		}, PRE_CONNECT_BUFFER_TIMEOUT);
	}
	stopPreConnectBuffer() {
		clearTimeout(this.autoStopPreConnectBuffer), this.localTrackRecorder &&= (this.localTrackRecorder.stop(), void 0);
	}
	getPreConnectBuffer() {
		return this.localTrackRecorder?.byteStream;
	}
	getPreConnectBufferMimeType() {
		return this.localTrackRecorder?.mimeType;
	}
}, LocalAudioTrack = class extends LocalTrack {
	get enhancedNoiseCancellation() {
		return this.isKrispNoiseFilterEnabled;
	}
	constructor(c, F) {
		let I = arguments.length > 2 && arguments[2] !== void 0 ? arguments[2] : !0, L = arguments.length > 3 ? arguments[3] : void 0, R = arguments.length > 4 ? arguments[4] : void 0;
		super(c, Track.Kind.Audio, F, I, R), this.stopOnMute = !1, this.isKrispNoiseFilterEnabled = !1, this.monitorSender = () => __awaiter(this, void 0, void 0, function* () {
			if (!this.sender) {
				this._currentBitrate = 0;
				return;
			}
			let c;
			try {
				c = yield this.getSenderStats();
			} catch (c) {
				this.log.error("could not get audio sender stats", Object.assign(Object.assign({}, this.logContext), { error: c }));
				return;
			}
			c && this.prevStats && (this._currentBitrate = computeBitrate(c, this.prevStats)), this.prevStats = c;
		}), this.handleKrispNoiseFilterEnable = () => {
			this.isKrispNoiseFilterEnabled = !0, this.log.debug("Krisp noise filter enabled", this.logContext), this.emit(TrackEvent.AudioTrackFeatureUpdate, this, AudioTrackFeature.TF_ENHANCED_NOISE_CANCELLATION, !0);
		}, this.handleKrispNoiseFilterDisable = () => {
			this.isKrispNoiseFilterEnabled = !1, this.log.debug("Krisp noise filter disabled", this.logContext), this.emit(TrackEvent.AudioTrackFeatureUpdate, this, AudioTrackFeature.TF_ENHANCED_NOISE_CANCELLATION, !1);
		}, this.audioContext = L, this.checkForSilence();
	}
	mute() {
		let c = Object.create(null, { mute: { get: () => super.mute } });
		return __awaiter(this, void 0, void 0, function* () {
			let F = yield this.muteLock.lock();
			try {
				return this.isMuted ? (this.log.debug("Track already muted", this.logContext), this) : (this.source === Track.Source.Microphone && this.stopOnMute && !this.isUserProvided && (this.log.debug("stopping mic track", this.logContext), this._mediaStreamTrack.stop()), yield c.mute.call(this), this);
			} finally {
				F();
			}
		});
	}
	unmute() {
		let c = Object.create(null, { unmute: { get: () => super.unmute } });
		return __awaiter(this, void 0, void 0, function* () {
			let F = yield this.muteLock.lock();
			try {
				return this.isMuted ? (this.source === Track.Source.Microphone && (this.stopOnMute || this._mediaStreamTrack.readyState === "ended" || this.pendingDeviceChange) && !this.isUserProvided && (this.log.debug("reacquiring mic track", this.logContext), yield this.restart(void 0, !0)), yield c.unmute.call(this), this) : (this.log.debug("Track already unmuted", this.logContext), this);
			} finally {
				F();
			}
		});
	}
	restartTrack(c) {
		return __awaiter(this, void 0, void 0, function* () {
			let F;
			if (c) {
				let I = constraintsForOptions({ audio: c });
				typeof I.audio != "boolean" && (F = I.audio);
			}
			yield this.restart(F);
		});
	}
	applyConstraints(c) {
		return __awaiter(this, void 0, void 0, function* () {
			let F = yield this.trackChangeLock.lock();
			try {
				let F = yield this._mediaStreamTrack.applyConstraints(c);
				return this._constraints = Object.assign(Object.assign({}, this._constraints), c), F;
			} finally {
				F();
			}
		});
	}
	restart(c, F) {
		let I = Object.create(null, { restart: { get: () => super.restart } });
		return __awaiter(this, void 0, void 0, function* () {
			let L = yield I.restart.call(this, c, F);
			return this.checkForSilence(), L;
		});
	}
	startMonitor() {
		isWeb() && (this.monitorInterval ||= setInterval(() => {
			this.monitorSender();
		}, monitorFrequency));
	}
	setProcessor(c) {
		return __awaiter(this, void 0, void 0, function* () {
			let F = yield this.trackChangeLock.lock();
			try {
				if (!isReactNative() && !this.audioContext) throw Error("Audio context needs to be set on LocalAudioTrack in order to enable processors");
				this.processor && (yield this.internalStopProcessor());
				let F = {
					kind: this.kind,
					track: this._mediaStreamTrack,
					audioContext: this.audioContext,
					localTrack: this
				};
				this.log.debug(`setting up audio processor ${c.name}`, this.logContext), yield c.init(F), this.processor = c, this.processor.processedTrack && (yield this.sender?.replaceTrack(this.processor.processedTrack), this.processor.processedTrack.addEventListener("enable-lk-krisp-noise-filter", this.handleKrispNoiseFilterEnable), this.processor.processedTrack.addEventListener("disable-lk-krisp-noise-filter", this.handleKrispNoiseFilterDisable)), this.emit(TrackEvent.TrackProcessorUpdate, this.processor);
			} finally {
				F();
			}
		});
	}
	setAudioContext(c) {
		this.audioContext = c;
	}
	getSenderStats() {
		return __awaiter(this, void 0, void 0, function* () {
			if (!this.sender?.getStats) return;
			let c = yield this.sender.getStats(), F;
			return c.forEach((I) => {
				if (I.type === "outbound-rtp") {
					F = {
						type: "audio",
						streamId: I.id,
						packetsSent: I.packetsSent,
						bytesSent: I.bytesSent,
						timestamp: I.timestamp
					};
					let L = c.get(I.remoteId);
					L && (F.packetsLost = L.packetsLost, F.jitter = L.jitter, F.roundTripTime = L.roundTripTime);
				}
			}), F;
		});
	}
	checkForSilence() {
		return __awaiter(this, void 0, void 0, function* () {
			let c = yield detectSilence(this);
			return c && (this.isMuted || this.log.debug("silence detected on local audio track", this.logContext), this.emit(TrackEvent.AudioSilenceDetected)), c;
		});
	}
};
function mediaTrackToLocalTrack(c, F, I) {
	switch (c.kind) {
		case "audio": return new LocalAudioTrack(c, F, !1, void 0, I);
		case "video": return new LocalVideoTrack(c, F, !1, I);
		default: throw new TrackInvalidError(`unsupported track type: ${c.kind}`);
	}
}
var presets169 = Object.values(VideoPresets), presets43 = Object.values(VideoPresets43), presetsScreenShare = Object.values(ScreenSharePresets), defaultSimulcastPresets169 = [VideoPresets.h180, VideoPresets.h360], defaultSimulcastPresets43 = [VideoPresets43.h180, VideoPresets43.h360], computeDefaultScreenShareSimulcastPresets = (c) => [{
	scaleResolutionDownBy: 2,
	fps: c.encoding.maxFramerate
}].map((F) => new VideoPreset(Math.floor(c.width / F.scaleResolutionDownBy), Math.floor(c.height / F.scaleResolutionDownBy), Math.max(15e4, Math.floor(c.encoding.maxBitrate / (F.scaleResolutionDownBy ** 2 * ((c.encoding.maxFramerate ?? 30) / (F.fps ?? 30))))), F.fps, c.encoding.priority)), videoRids = [
	"q",
	"h",
	"f"
];
function computeVideoEncodings(c, F, I, L) {
	let R = L?.videoEncoding;
	c && (R = L?.screenShareEncoding);
	let z = L?.simulcast, B = L?.scalabilityMode, V = L?.videoCodec, H = isSVCSimulcast(V, L);
	if (!R && !z && !B || !F || !I) return [{}];
	R || (R = determineAppropriateEncoding(c, F, I, V), livekitLogger.debug("using video encoding", R));
	let U = R.maxFramerate, W = new VideoPreset(F, I, R.maxBitrate, R.maxFramerate, R.priority);
	if (B && isSVCCodec(V) && !H) {
		let c = new ScalabilityMode(B), F = [];
		if (c.spatial > 3) throw Error(`unsupported scalabilityMode: ${B}`);
		let I = getBrowser();
		if (usesLegacySVCEncodings()) {
			let L = c.suffix == "h" ? 2 : 3, z = isSafariSvcApi(I);
			for (let I = 0; I < c.spatial; I += 1) F.push({
				rid: videoRids[2 - I],
				maxBitrate: R.maxBitrate / L ** +I,
				maxFramerate: W.encoding.maxFramerate,
				scaleResolutionDownBy: z ? 2 ** I : void 0
			});
			F[0].scalabilityMode = B;
		} else F.push({
			maxBitrate: R.maxBitrate,
			maxFramerate: W.encoding.maxFramerate,
			scalabilityMode: B
		});
		return W.encoding.priority && (F[0].priority = W.encoding.priority, F[0].networkPriority = W.encoding.priority), livekitLogger.debug("using svc encoding", { encodings: F }), F;
	}
	if (!z) return [R];
	let G = (c) => (H && c.forEach((c) => {
		c.scalabilityMode = B;
	}), c), K;
	K = c ? sortPresets(L?.screenShareSimulcastLayers) ?? defaultSimulcastLayers(c, W) : sortPresets(L?.videoSimulcastLayers) ?? defaultSimulcastLayers(c, W);
	let q;
	if (K.length > 0) {
		let c = K[0];
		K.length > 1 && (q = _slicedToArray(K, 2)[1]);
		let L = Math.max(F, I);
		if (L >= 960 && q) return G(encodingsFromPresets(F, I, [
			c,
			q,
			W
		], U));
		if (L >= 480) return G(encodingsFromPresets(F, I, [c, W], U));
	}
	return G(encodingsFromPresets(F, I, [W]));
}
function computeStartTargetBitrate(c, F, I) {
	return isSVCCodec(c) && !isSVCSimulcast(c, F) ? I[0]?.maxBitrate ?? 0 : I.reduce((c, F) => c + (F.maxBitrate ?? 0), 0);
}
function computeTrackBackupEncodings(c, F, I) {
	if (!I.backupCodec || I.backupCodec === !0 || I.backupCodec.codec === I.videoCodec) return;
	F !== I.backupCodec.codec && livekitLogger.warn("requested a different codec than specified as backup", {
		serverRequested: F,
		backup: I.backupCodec.codec
	}), I.videoCodec = F, I.videoEncoding = I.backupCodec.encoding;
	let L = c.mediaStreamTrack.getSettings(), R = L.width ?? c.dimensions?.width, z = L.height ?? c.dimensions?.height;
	return c.source === Track.Source.ScreenShare && I.simulcast && (I.simulcast = !1), computeVideoEncodings(c.source === Track.Source.ScreenShare, R, z, I);
}
function determineAppropriateEncoding(c, F, I, L) {
	let R = presetsForResolution(c, F, I), z = R[0].encoding, B = Math.max(F, I);
	for (let c = 0; c < R.length; c += 1) {
		let F = R[c];
		if (z = F.encoding, F.width >= B) break;
	}
	if (L) switch (L) {
		case "av1":
		case "h265":
			z = Object.assign({}, z), z.maxBitrate *= .7;
			break;
		case "vp9":
			z = Object.assign({}, z), z.maxBitrate *= .85;
			break;
	}
	return z;
}
function presetsForResolution(c, F, I) {
	if (c) return presetsScreenShare;
	let L = F > I ? F / I : I / F;
	return Math.abs(L - 16 / 9) < Math.abs(L - 4 / 3) ? presets169 : presets43;
}
function defaultSimulcastLayers(c, F) {
	if (c) return computeDefaultScreenShareSimulcastPresets(F);
	let I = F.width, L = F.height, R = I > L ? I / L : L / I;
	return Math.abs(R - 16 / 9) < Math.abs(R - 4 / 3) ? defaultSimulcastPresets169 : defaultSimulcastPresets43;
}
function encodingsFromPresets(c, F, I, L) {
	let R = [];
	if (I.forEach((I, z) => {
		if (z >= videoRids.length) return;
		let B = Math.min(c, F), V = {
			rid: videoRids[z],
			scaleResolutionDownBy: Math.max(1, B / Math.min(I.width, I.height)),
			maxBitrate: I.encoding.maxBitrate
		}, H = L && I.encoding.maxFramerate ? Math.min(L, I.encoding.maxFramerate) : I.encoding.maxFramerate;
		H && (V.maxFramerate = H);
		let U = getBrowser(), W = U?.name === "Firefox" && U.os !== "iOS" || z === 0;
		I.encoding.priority && W && (V.priority = I.encoding.priority, V.networkPriority = I.encoding.priority), R.push(V);
	}), isReactNative() && getReactNativeOs() === "ios") {
		let c;
		R.forEach((F) => {
			c ? F.maxFramerate && F.maxFramerate > c && (c = F.maxFramerate) : c = F.maxFramerate;
		});
		let F = !0;
		R.forEach((I) => {
			I.maxFramerate != c && (F && (F = !1, livekitLogger.info("Simulcast on iOS React-Native requires all encodings to share the same framerate.")), livekitLogger.info(`Setting framerate of encoding "${I.rid ?? ""}" to ${c}`), I.maxFramerate = c);
		});
	}
	return R;
}
function sortPresets(c) {
	if (c) return c.slice().sort((c, F) => {
		let I = c.encoding, L = F.encoding;
		return I.maxBitrate > L.maxBitrate ? 1 : I.maxBitrate < L.maxBitrate ? -1 : I.maxBitrate === L.maxBitrate && I.maxFramerate && L.maxFramerate ? I.maxFramerate > L.maxFramerate ? 1 : -1 : 0;
	});
}
var ScalabilityMode = class {
	constructor(c) {
		let F = c.match(/^L(\d)T(\d)(h|_KEY|_KEY_SHIFT){0,1}$/);
		if (!F) throw Error("invalid scalability mode");
		if (this.spatial = parseInt(F[1]), this.temporal = parseInt(F[2]), F.length > 3) switch (F[3]) {
			case "h":
			case "_KEY":
			case "_KEY_SHIFT": this.suffix = F[3];
		}
	}
	toString() {
		return `L${this.spatial}T${this.temporal}${this.suffix ?? ""}`;
	}
};
function getDefaultDegradationPreference(c) {
	switch (c.source) {
		case Track.Source.Camera: return "maintain-framerate";
		case Track.Source.ScreenShare: return "maintain-resolution";
		default: return "balanced";
	}
}
var refreshSubscribedCodecAfterNewCodec = 5e3, LocalVideoTrack = class extends LocalTrack {
	get sender() {
		return this._sender;
	}
	set sender(c) {
		this._sender = c, this.degradationPreference && this.setDegradationPreference(this.degradationPreference);
	}
	constructor(c, F) {
		let I = arguments.length > 2 && arguments[2] !== void 0 ? arguments[2] : !0, L = arguments.length > 3 ? arguments[3] : void 0;
		super(c, Track.Kind.Video, F, I, L), this.simulcastCodecs = /* @__PURE__ */ new Map(), this.degradationPreference = "balanced", this.isCpuConstrained = !1, this.optimizeForPerformance = !1, this.monitorSender = () => __awaiter(this, void 0, void 0, function* () {
			if (!this.sender) {
				this._currentBitrate = 0;
				return;
			}
			let c;
			try {
				c = yield this.getSenderStats();
			} catch (c) {
				this.log.error("could not get video sender stats", Object.assign(Object.assign({}, this.logContext), { error: c }));
				return;
			}
			let F = new Map(c.map((c) => [c.rid, c])), I = c.some((c) => c.qualityLimitationReason === "cpu");
			if (I !== this.isCpuConstrained && (this.isCpuConstrained = I, this.isCpuConstrained && this.emit(TrackEvent.CpuConstrained)), this.prevStats) {
				let c = 0;
				F.forEach((F, I) => {
					let L = this.prevStats?.get(I);
					c += computeBitrate(F, L);
				}), this._currentBitrate = c;
			}
			this.prevStats = F;
		}), this.senderLock = new _();
	}
	get isSimulcast() {
		return !!(this.sender && this.sender.getParameters().encodings.length > 1);
	}
	startMonitor(c) {
		if (this.signalClient = c, !isWeb()) return;
		let F = this.sender?.getParameters();
		F && (this.encodings = F.encodings), !this.monitorInterval && (this.monitorInterval = setInterval(() => {
			this.monitorSender();
		}, monitorFrequency));
	}
	stop() {
		this._mediaStreamTrack.getConstraints(), this.simulcastCodecs.forEach((c) => {
			c.mediaStreamTrack.stop();
		}), super.stop();
	}
	pauseUpstream() {
		let c = Object.create(null, { pauseUpstream: { get: () => super.pauseUpstream } });
		return __awaiter(this, void 0, void 0, function* () {
			var F, I, L, R;
			yield c.pauseUpstream.call(this);
			try {
				for (var z = !0, B = __asyncValues(this.simulcastCodecs.values()), V; V = yield B.next(), F = V.done, !F; z = !0) R = V.value, z = !1, yield R.sender?.replaceTrack(null);
			} catch (c) {
				I = { error: c };
			} finally {
				try {
					!z && !F && (L = B.return) && (yield L.call(B));
				} finally {
					if (I) throw I.error;
				}
			}
		});
	}
	resumeUpstream() {
		let c = Object.create(null, { resumeUpstream: { get: () => super.resumeUpstream } });
		return __awaiter(this, void 0, void 0, function* () {
			var F, I, L, R;
			yield c.resumeUpstream.call(this);
			try {
				for (var z = !0, B = __asyncValues(this.simulcastCodecs.values()), V; V = yield B.next(), F = V.done, !F; z = !0) {
					R = V.value, z = !1;
					let c = R;
					yield c.sender?.replaceTrack(c.mediaStreamTrack);
				}
			} catch (c) {
				I = { error: c };
			} finally {
				try {
					!z && !F && (L = B.return) && (yield L.call(B));
				} finally {
					if (I) throw I.error;
				}
			}
		});
	}
	mute() {
		let c = Object.create(null, { mute: { get: () => super.mute } });
		return __awaiter(this, void 0, void 0, function* () {
			let F = yield this.muteLock.lock();
			try {
				return this.isMuted ? (this.log.debug("Track already muted", this.logContext), this) : (this.source === Track.Source.Camera && !this.isUserProvided && (this.log.debug("stopping camera track", this.logContext), this._mediaStreamTrack.stop()), yield c.mute.call(this), this);
			} finally {
				F();
			}
		});
	}
	unmute() {
		let c = Object.create(null, { unmute: { get: () => super.unmute } });
		return __awaiter(this, void 0, void 0, function* () {
			let F = yield this.muteLock.lock();
			try {
				return this.isMuted ? (this.source === Track.Source.Camera && !this.isUserProvided && (this.log.debug("reacquiring camera track", this.logContext), yield this.restart(void 0, !0)), yield c.unmute.call(this), this) : (this.log.debug("Track already unmuted", this.logContext), this);
			} finally {
				F();
			}
		});
	}
	setTrackMuted(c) {
		super.setTrackMuted(c);
		for (let F of this.simulcastCodecs.values()) F.mediaStreamTrack.enabled = !c;
	}
	getSenderStats() {
		return __awaiter(this, void 0, void 0, function* () {
			if (!this.sender?.getStats) return [];
			let c = [], F = yield this.sender.getStats();
			return F.forEach((I) => {
				if (I.type === "outbound-rtp") {
					let L = {
						type: "video",
						streamId: I.id,
						frameHeight: I.frameHeight,
						frameWidth: I.frameWidth,
						framesPerSecond: I.framesPerSecond,
						framesSent: I.framesSent,
						firCount: I.firCount,
						pliCount: I.pliCount,
						nackCount: I.nackCount,
						packetsSent: I.packetsSent,
						bytesSent: I.bytesSent,
						qualityLimitationReason: I.qualityLimitationReason,
						qualityLimitationDurations: I.qualityLimitationDurations,
						qualityLimitationResolutionChanges: I.qualityLimitationResolutionChanges,
						rid: I.rid ?? I.id,
						retransmittedPacketsSent: I.retransmittedPacketsSent,
						targetBitrate: I.targetBitrate,
						timestamp: I.timestamp
					}, R = F.get(I.remoteId);
					R && (L.jitter = R.jitter, L.packetsLost = R.packetsLost, L.roundTripTime = R.roundTripTime), c.push(L);
				}
			}), c.sort((c, F) => (F.frameWidth ?? 0) - (c.frameWidth ?? 0)), c;
		});
	}
	isSvcPublish(c) {
		return isSVCCodec(c) && !isSVCSimulcast(c, this.publishOptions);
	}
	setPublishingQuality(c) {
		let F = [];
		for (let I = VideoQuality.LOW; I <= VideoQuality.HIGH; I += 1) F.push(new SubscribedQuality({
			quality: I,
			enabled: I <= c
		}));
		this.log.debug(`setting publishing quality. max quality ${c}`, this.logContext), this.setPublishingLayers(this.isSvcPublish(this.codec), F);
	}
	restartTrack(c) {
		return __awaiter(this, void 0, void 0, function* () {
			var F, I, L, R;
			let z;
			if (c) {
				let F = constraintsForOptions({ video: c });
				typeof F.video != "boolean" && (z = F.video);
			}
			yield this.restart(z), this.isCpuConstrained = !1;
			try {
				for (var B = !0, V = __asyncValues(this.simulcastCodecs.values()), H; H = yield V.next(), F = H.done, !F; B = !0) {
					R = H.value, B = !1;
					let c = R;
					c.sender && c.sender.transport?.state !== "closed" && (c.mediaStreamTrack = this.mediaStreamTrack.clone(), yield c.sender.replaceTrack(c.mediaStreamTrack));
				}
			} catch (c) {
				I = { error: c };
			} finally {
				try {
					!B && !F && (L = V.return) && (yield L.call(V));
				} finally {
					if (I) throw I.error;
				}
			}
			yield this.onSenderTrackSwapped();
		});
	}
	onSenderTrackSwapped() {
		return __awaiter(this, void 0, void 0, function* () {
			yield this.refreshSenderEncodings();
		});
	}
	refreshSenderEncodings() {
		return __awaiter(this, void 0, void 0, function* () {
			if (!this.sender || !this.publishOptions || this.optimizeForPerformance) return;
			let c = yield this.senderLock.lock();
			try {
				let c;
				try {
					c = yield this.waitForDimensions();
				} catch (c) {
					this.log.warn("could not determine new track dimensions, skipping encoding recompute", Object.assign(Object.assign({}, this.logContext), { error: c }));
					return;
				}
				if (this.lastEncodedDimensions && this.lastEncodedDimensions.width === c.width && this.lastEncodedDimensions.height === c.height) return;
				let I = computeVideoEncodings(this.source === Track.Source.ScreenShare, c.width, c.height, Object.assign({}, this.publishOptions));
				yield this.applyEncodingsToSender(this.sender, I), this.encodings = I, this.lastEncodedDimensions = c;
				for (let c of this.simulcastCodecs) {
					var F = _slicedToArray(c, 2);
					let I = F[0], L = F[1];
					if (!L.sender || L.sender.transport?.state === "closed" || !isBackupVideoCodec(I)) continue;
					let R = Object.assign({}, this.publishOptions), z = computeTrackBackupEncodings(this, I, R);
					z && (yield this.applyEncodingsToSender(L.sender, z), L.encodings = z);
				}
			} catch (c) {
				this.log.warn("failed to apply recomputed encodings", Object.assign(Object.assign({}, this.logContext), { error: c }));
			} finally {
				c();
			}
		});
	}
	applyEncodingsToSender(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			let I = c.getParameters();
			!I.encodings || I.encodings.length !== F.length || (I.encodings.forEach((c, I) => {
				if (c.active === !1) return;
				let L = F[I];
				L.scaleResolutionDownBy !== void 0 && (c.scaleResolutionDownBy = L.scaleResolutionDownBy), L.maxBitrate !== void 0 && (c.maxBitrate = L.maxBitrate), L.maxFramerate !== void 0 && (c.maxFramerate = L.maxFramerate), L.priority !== void 0 && (c.priority = L.priority, c.networkPriority = L.priority);
			}), this.log.debug("updating sender encodings after track restart", Object.assign(Object.assign({}, this.logContext), { encodings: I.encodings })), yield c.setParameters(I));
		});
	}
	setProcessor(c) {
		let F = Object.create(null, { setProcessor: { get: () => super.setProcessor } });
		return __awaiter(this, arguments, void 0, function(c) {
			var I = this;
			let L = arguments.length > 1 && arguments[1] !== void 0 ? arguments[1] : !0;
			return function* () {
				var R, z, B, V;
				if (yield F.setProcessor.call(I, c, L), I.processor?.processedTrack) try {
					for (var H = !0, U = __asyncValues(I.simulcastCodecs.values()), W; W = yield U.next(), R = W.done, !R; H = !0) V = W.value, H = !1, yield V.sender?.replaceTrack(I.processor.processedTrack);
				} catch (c) {
					z = { error: c };
				} finally {
					try {
						!H && !R && (B = U.return) && (yield B.call(U));
					} finally {
						if (z) throw z.error;
					}
				}
			}();
		});
	}
	setDegradationPreference(c) {
		return __awaiter(this, void 0, void 0, function* () {
			this.degradationPreference = c, yield this.applyDegradationPreference(this.sender);
			for (let c of this.simulcastCodecs.values()) yield this.applyDegradationPreference(c.sender);
		});
	}
	applyDegradationPreference(c) {
		return __awaiter(this, void 0, void 0, function* () {
			if (c) try {
				this.log.debug(`setting degradationPreference to ${this.degradationPreference}`, this.logContext);
				let F = c.getParameters();
				F.degradationPreference = this.degradationPreference, yield c.setParameters(F);
			} catch (c) {
				this.log.warn("failed to set degradationPreference", Object.assign({ error: c }, this.logContext));
			}
		});
	}
	addSimulcastTrack(c, F) {
		if (this.simulcastCodecs.has(c)) {
			this.log.error(`${c} already added, skipping adding simulcast codec`, this.logContext);
			return;
		}
		let I = {
			codec: c,
			mediaStreamTrack: this.mediaStreamTrack.clone(),
			sender: void 0,
			encodings: F
		};
		return this.simulcastCodecs.set(c, I), I;
	}
	setSimulcastTrackSender(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			let I = this.simulcastCodecs.get(c);
			I && (I.sender = F, yield this.applyDegradationPreference(F), setTimeout(() => {
				this.refreshSubscribedCodecs();
			}, refreshSubscribedCodecAfterNewCodec));
		});
	}
	refreshSubscribedCodecs() {
		return __awaiter(this, void 0, void 0, function* () {
			if (this.subscribedCodecs) return this.setPublishingCodecs(this.subscribedCodecs).catch((c) => this.log.warn("failed to refresh codec for track", Object.assign(Object.assign({}, this.logContext), { error: c })));
		});
	}
	setPublishingCodecs(c) {
		return __awaiter(this, void 0, void 0, function* () {
			var F, I, L, R, z, B, V;
			if (this.log.debug("setting publishing codecs", Object.assign(Object.assign({}, this.logContext), {
				codecs: c,
				currentCodec: this.codec
			})), !this.codec && c.length > 0) return yield this.setPublishingLayers(this.isSvcPublish(c[0].codec), c[0].qualities), [];
			this.subscribedCodecs = c;
			let H = [];
			try {
				for (F = !0, I = __asyncValues(c); L = yield I.next(), R = L.done, !R; F = !0) {
					V = L.value, F = !1;
					let c = V;
					if (!this.codec || this.codec === c.codec) yield this.setPublishingLayers(this.isSvcPublish(c.codec), c.qualities);
					else {
						let F = this.simulcastCodecs.get(c.codec);
						if (this.log.debug(`try setPublishingCodec for ${c.codec}`, Object.assign(Object.assign({}, this.logContext), { simulcastCodecInfo: F })), !F || !F.sender) {
							for (let F of c.qualities) if (F.enabled) {
								H.push(c.codec);
								break;
							}
						} else F.encodings && (this.log.debug(`try setPublishingLayersForSender ${c.codec}`, this.logContext), yield setPublishingLayersForSender(F.sender, F.encodings, c.qualities, this.senderLock, this.isSvcPublish(c.codec), this.log, this.logContext));
					}
				}
			} catch (c) {
				z = { error: c };
			} finally {
				try {
					!F && !R && (B = I.return) && (yield B.call(I));
				} finally {
					if (z) throw z.error;
				}
			}
			return H;
		});
	}
	setPublishingLayers(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			if (this.optimizeForPerformance) {
				this.log.info("skipping setPublishingLayers due to optimized publishing performance", Object.assign(Object.assign({}, this.logContext), { qualities: F }));
				return;
			}
			this.log.debug("setting publishing layers", Object.assign(Object.assign({}, this.logContext), { qualities: F })), !(!this.sender || !this.encodings) && (yield setPublishingLayersForSender(this.sender, this.encodings, F, this.senderLock, c, this.log, this.logContext));
		});
	}
	prioritizePerformance() {
		return __awaiter(this, void 0, void 0, function* () {
			if (!this.sender) throw Error("sender not found");
			let c = yield this.senderLock.lock();
			try {
				this.optimizeForPerformance = !0;
				let c = this.sender.getParameters();
				c.encodings = c.encodings.map((c, F) => Object.assign(Object.assign({}, c), {
					active: F === 0,
					scaleResolutionDownBy: Math.max(1, Math.ceil((this.mediaStreamTrack.getSettings().height ?? 360) / 360)),
					scalabilityMode: F === 0 && isSVCCodec(this.codec) ? "L1T3" : void 0,
					maxFramerate: F === 0 ? 15 : 0,
					maxBitrate: F === 0 ? c.maxBitrate : 0
				})), this.log.debug("setting performance optimised encodings", Object.assign(Object.assign({}, this.logContext), { encodings: c.encodings })), this.encodings = c.encodings, yield this.sender.setParameters(c);
			} catch (c) {
				this.log.error("failed to set performance optimised encodings", Object.assign(Object.assign({}, this.logContext), { error: c })), this.optimizeForPerformance = !1;
			} finally {
				c();
			}
		});
	}
	handleAppVisibilityChanged() {
		let c = Object.create(null, { handleAppVisibilityChanged: { get: () => super.handleAppVisibilityChanged } });
		return __awaiter(this, void 0, void 0, function* () {
			yield c.handleAppVisibilityChanged.call(this), isMobile() && this.isInBackground && this.source === Track.Source.Camera && (this._mediaStreamTrack.enabled = !1);
		});
	}
};
function setPublishingLayersForSender(c, F, I, L, R, z, B) {
	return __awaiter(this, void 0, void 0, function* () {
		let V = yield L.lock();
		z.debug("setPublishingLayersForSender", Object.assign(Object.assign({}, B), {
			sender: c,
			qualities: I,
			senderEncodings: F
		}));
		try {
			let L = c.getParameters(), V = L.encodings;
			if (!V) return;
			if (V.length !== F.length) {
				z.warn("cannot set publishing layers, encodings mismatch", Object.assign(Object.assign({}, B), {
					encodings: V,
					senderEncodings: F
				}));
				return;
			}
			let H = !1;
			R && I.some((c) => c.enabled) && I.forEach((c) => c.enabled = !0), V.forEach((c, L) => {
				let R = c.rid ?? "";
				R === "" && (R = "q");
				let V = videoQualityForRid(R), U = I.find((c) => c.quality === V);
				U && c.active !== U.enabled && (H = !0, c.active = U.enabled, z.debug(`setting layer ${U.quality} to ${c.active ? "enabled" : "disabled"}`, B), isFireFox() && (U.enabled ? (c.scaleResolutionDownBy = F[L].scaleResolutionDownBy, c.maxBitrate = F[L].maxBitrate, c.maxFrameRate = F[L].maxFrameRate) : (c.scaleResolutionDownBy = 4, c.maxBitrate = 10, c.maxFrameRate = 2)));
			}), H && (L.encodings = V, z.debug("setting encodings", Object.assign(Object.assign({}, B), { encodings: L.encodings })), yield c.setParameters(L));
		} finally {
			V();
		}
	});
}
function videoQualityForRid(c) {
	switch (c) {
		case "f": return VideoQuality.HIGH;
		case "h": return VideoQuality.MEDIUM;
		case "q": return VideoQuality.LOW;
		default: return VideoQuality.HIGH;
	}
}
function videoLayersFromEncodings(c, F, I, L) {
	if (!I) return [new VideoLayer({
		quality: VideoQuality.HIGH,
		width: c,
		height: F,
		bitrate: 0,
		ssrc: 0
	})];
	if (L) {
		let L = I[0].scalabilityMode, R = new ScalabilityMode(L), z = [], B = R.suffix == "h" ? 1.5 : 2, V = R.suffix == "h" ? 2 : 3;
		for (let L = 0; L < R.spatial; L += 1) z.push(new VideoLayer({
			quality: Math.min(VideoQuality.HIGH, R.spatial - 1) - L,
			width: Math.ceil(c / B ** +L),
			height: Math.ceil(F / B ** +L),
			bitrate: I[0].maxBitrate ? Math.ceil(I[0].maxBitrate / V ** +L) : 0,
			ssrc: 0
		}));
		return z;
	}
	return I.map((I) => {
		let L = I.scaleResolutionDownBy ?? 1;
		return new VideoLayer({
			quality: videoQualityForRid(I.rid ?? ""),
			width: Math.ceil(c / L),
			height: Math.ceil(F / L),
			bitrate: I.maxBitrate ?? 0,
			ssrc: 0
		});
	});
}
var minReconnectWait = 2 * 1e3, leaveReconnect = "leave-reconnect", connectionQualityLostTimeout = 10 * 1e3, reliabeReceiveStateTTL = 3e4, initialMediaSectionsAudio = 3, initialMediaSectionsVideo = 3, PCState;
(function(c) {
	c[c.New = 0] = "New", c[c.Connected = 1] = "Connected", c[c.Disconnected = 2] = "Disconnected", c[c.Reconnecting = 3] = "Reconnecting", c[c.Closed = 4] = "Closed";
})(PCState ||= {});
var DEFAULT_MAX_MESSAGE_SIZE = 64e3, RTCEngine = class extends eventsExports.EventEmitter {
	get isClosed() {
		return this._isClosed;
	}
	get isNewlyCreated() {
		return this._isNewlyCreated;
	}
	get pendingReconnect() {
		return !!this.reconnectTimeout;
	}
	get serverVersion() {
		return this.latestJoinResponse?.serverInfo?.version || this.latestJoinResponse?.serverVersion || void 0;
	}
	get reliableChannel() {
		return this.dataChannels.reliable;
	}
	get lossyChannel() {
		return this.dataChannels.lossy;
	}
	get dataTrackChannel() {
		return this.dataChannels.dataTrack;
	}
	constructor(c) {
		super(), this.options = c, this.rtcConfig = {}, this.peerConnectionTimeout = roomConnectOptionDefaults.peerConnectionTimeout, this.fullReconnectOnNext = !1, this.latestRemoteOfferId = 0, this.subscriberPrimary = !1, this.pcState = PCState.New, this._isClosed = !0, this._isNewlyCreated = !0, this.pendingTrackResolvers = {}, this.reconnectAttempts = 0, this.reconnectStart = 0, this.attemptingReconnect = !1, this.joinAttempts = 0, this.maxJoinAttempts = 1, this.shouldFailNext = !1, this.shouldFailOnV1Path = !1, this.log = livekitLogger, this.reliableReceivedState = new TTLMap(reliabeReceiveStateTTL), this.midToTrackId = {}, this.isWaitingForNetworkReconnect = !1, this.pendingNegotiationAborts = /* @__PURE__ */ new Set(), this.handleDataChannel = (c) => __awaiter(this, [c], void 0, function(c) {
			var F = this;
			let I = c.channel;
			return function* () {
				I && F.dataChannels.adoptSubscriberChannel(I) && F.log.debug(`on data channel ${I.id}, ${I.label}`);
			}();
		}), this.handleDataMessage = (c) => __awaiter(this, void 0, void 0, function* () {
			let F = yield this.dataProcessLock.lock();
			try {
				let F = yield this.decodeDataMessage(c);
				if (!F) return;
				let I = DataPacket.fromBinary(F);
				if (I.sequence > 0 && I.participantSid !== "") {
					let c = this.reliableReceivedState.get(I.participantSid);
					if (c && I.sequence <= c) return;
					this.reliableReceivedState.set(I.participantSid, I.sequence);
				}
				if (I.value?.case === "speaker") this.emit(EngineEvent.ActiveSpeakersUpdate, I.value.value.speakers);
				else if (I.value?.case === "encryptedPacket") {
					if (!this.e2eeManager) {
						this.log.error("Received encrypted packet but E2EE not set up");
						return;
					}
					let c;
					try {
						c = yield this.e2eeManager.handleEncryptedData(I.value.value.encryptedValue, I.value.value.iv, I.participantIdentity, I.value.value.keyIndex);
					} catch (c) {
						this.log.debug("failed to decrypt data packet", {
							error: c,
							participantIdentity: I.participantIdentity
						});
						return;
					}
					let F = new DataPacket({
						value: EncryptedPacketPayload.fromBinary(c.payload).value,
						participantIdentity: I.participantIdentity,
						participantSid: I.participantSid
					});
					F.value?.case === "user" && applyUserDataCompat(F, F.value.value), this.emit(EngineEvent.DataPacketReceived, F, I.value.value.encryptionType);
				} else I.value?.case === "user" && applyUserDataCompat(I, I.value.value), this.emit(EngineEvent.DataPacketReceived, I, Encryption_Type.NONE);
			} finally {
				F();
			}
		}), this.handleDataTrackMessage = (c) => __awaiter(this, void 0, void 0, function* () {
			let F = yield this.decodeDataMessage(c);
			F && this.emit("dataTrackPacketReceived", F);
		}), this.handleDataError = (c) => {
			if (this._isClosed) return;
			let F = c.currentTarget.maxRetransmits === 0 ? "lossy" : "reliable";
			if (typeof RTCErrorEvent < "u" && c instanceof RTCErrorEvent && c.error) {
				let I = c.error;
				this.log.error(`DataChannel error on ${F}: ${I.message}`, {
					error: I,
					errorDetail: I.errorDetail,
					sctpCauseCode: I.sctpCauseCode
				});
			} else this.log.error(`Unknown DataChannel error on ${F}`, { event: c });
		}, this.handleDataChannelClose = (c) => () => {
			!this._isClosed && this.pcManager?.publisher.getConnectionState() === "connected" && this.log.error(`publisher data channel '${DataChannelKind[c]}' closed unexpectedly`, this.logContext);
		}, this.handleDisconnect = (c, F) => {
			if (this._isClosed) return;
			this.log.warn(`${c} disconnected`), this.reconnectAttempts === 0 && (this.reconnectStart = Date.now());
			let I = (c) => {
				this.log.warn(`could not recover connection after ${this.reconnectAttempts} attempts, ${c}ms. giving up`), this.emit(EngineEvent.Disconnected), this.close(`gave up reconnecting after ${this.reconnectAttempts} attempts, ${c}ms`);
			}, L = Date.now() - this.reconnectStart, R = this.getNextRetryDelay({
				elapsedMs: L,
				retryCount: this.reconnectAttempts
			});
			if (R === null) {
				I(L);
				return;
			}
			c === leaveReconnect && (R = 0), this.log.debug(`reconnecting in ${R}ms`), this.clearReconnectTimeout(), this.token && this.emit(EngineEvent.TokenRefreshed, this.token), this.reconnectTimeout = CriticalTimers.setTimeout(() => this.attemptReconnect(F).finally(() => this.reconnectTimeout = void 0), R);
		}, this.waitForRestarted = () => new Promise((c, F) => {
			this.pcState === PCState.Connected && c();
			let I = () => {
				this.off(EngineEvent.Disconnected, L), c();
			}, L = () => {
				this.off(EngineEvent.Restarted, I), F();
			};
			this.once(EngineEvent.Restarted, I), this.once(EngineEvent.Disconnected, L);
		}), this.onRtpMapAvailable = (c) => {
			let F = /* @__PURE__ */ new Map();
			c.forEach((c) => {
				let I = c.codec.toLowerCase();
				isVideoCodec(I) && F.set(c.payload, I);
			}), this.emit(EngineEvent.RTPVideoMapUpdate, F);
		}, this.handleBrowserOnLine = () => __awaiter(this, void 0, void 0, function* () {
			this.url && (yield fetch(toHttpUrl(this.url), { method: "HEAD" }).then((c) => c.ok).catch(() => !1)) && (this.log.info("detected network reconnected"), (this.client.currentState === SignalConnectionState.RECONNECTING || this.isWaitingForNetworkReconnect && this.client.currentState === SignalConnectionState.CONNECTED) && (this.clearReconnectTimeout(), this.attemptReconnect(ReconnectReason.RR_SIGNAL_DISCONNECTED), this.isWaitingForNetworkReconnect = !1));
		}), this.handleBrowserOffline = () => __awaiter(this, void 0, void 0, function* () {
			if (this.url) try {
				yield Promise.race([fetch(toHttpUrl(this.url), { method: "HEAD" }), sleep(4e3).then(() => Promise.reject())]);
			} catch {
				window.navigator.onLine === !1 && (this.log.info("detected network interruption"), this.isWaitingForNetworkReconnect = !0);
			}
		}), this.log = getLogger(c.loggerName ?? LoggerNames.Engine, () => this.logContext), this.loggerOptions = {
			loggerName: c.loggerName,
			loggerContextCb: () => this.logContext
		}, this.client = new SignalClient(void 0, this.loggerOptions), this.client.signalLatency = this.options.expSignalLatency, this.reconnectPolicy = this.options.reconnectPolicy, this.closingLock = new _(), this.dataProcessLock = new _(), this.dataChannels = new DataChannelManager({
			isEngineClosed: () => this.isClosed,
			isReconnecting: () => this.attemptingReconnect,
			onDataMessage: (c) => this.handleDataMessage(c),
			onDataTrackMessage: (c) => this.handleDataTrackMessage(c),
			onDataError: (c) => this.handleDataError(c),
			onChannelClose: (c) => this.handleDataChannelClose(c)(),
			onBufferStatusChanged: (c, F) => this.emit(EngineEvent.DCBufferStatusChanged, F, c)
		}), this.client.onParticipantUpdate = (c) => this.emit(EngineEvent.ParticipantUpdate, c), this.client.onConnectionQuality = (c) => {
			this.handleLocalConnectionQuality(c), this.emit(EngineEvent.ConnectionQualityUpdate, c);
		}, this.client.onRoomUpdate = (c) => this.emit(EngineEvent.RoomUpdate, c), this.client.onSubscriptionError = (c) => this.emit(EngineEvent.SubscriptionError, c), this.client.onSubscriptionPermissionUpdate = (c) => this.emit(EngineEvent.SubscriptionPermissionUpdate, c), this.client.onSpeakersChanged = (c) => this.emit(EngineEvent.SpeakersChanged, c), this.client.onStreamStateUpdate = (c) => this.emit(EngineEvent.StreamStateChanged, c), this.client.onRequestResponse = (c) => this.emit(EngineEvent.SignalRequestResponse, c), this.client.onParticipantUpdate = (c) => this.emit(EngineEvent.ParticipantUpdate, c), this.client.onJoined = (c) => this.emit(EngineEvent.Joined, c);
		let F = () => {
			for (let c of Array.from(this.pendingNegotiationAborts)) c();
		};
		this.on(EngineEvent.Closing, F), this.on(EngineEvent.Restarting, F);
	}
	get logContext() {
		return {
			room: this.latestJoinResponse?.room?.name,
			roomID: this.latestJoinResponse?.room?.sid,
			participant: this.latestJoinResponse?.participant?.identity,
			participantID: this.participantSid
		};
	}
	join(c, F, I, L) {
		return __awaiter(this, arguments, void 0, function(c, F, I, L) {
			var R = this;
			let z = arguments.length > 4 && arguments[4] !== void 0 ? arguments[4] : !1;
			return function* () {
				var B;
				R._isNewlyCreated = !1, R.url = c, R.token = F, R.signalOpts = I, R.maxJoinAttempts = I.maxRetries;
				try {
					R.joinAttempts += 1, R.setupSignalClientCallbacks();
					let V = !z && isPublisherOfferWithJoinSupported(), H;
					if (V) {
						R.pcManager || (yield R.configure(), R.applyInitialPublisherLayout());
						let c = yield R.pcManager?.publisher.createInitialOffer();
						c && (H = toProtoSessionDescription(c.offer, c.offerId));
					}
					if (L?.aborted) throw ConnectionError.cancelled("Connection aborted");
					if (!z && R.shouldFailOnV1Path) throw R.shouldFailOnV1Path = !1, ConnectionError.serviceNotFound("Simulated v1 path failure", "v0-rtc");
					let U = yield R.client.join(c, F, I, L, z, H);
					R._isClosed = !1, R.latestJoinResponse = U, R.participantSid = U.participant?.sid, R.subscriberPrimary = U.subscriberPrimary, V ? (B = R.pcManager) == null || B.updateConfiguration(R.makeRTCConfiguration(U)) : (R.pcManager || (yield R.configure(U, !z), z || R.applyInitialPublisherLayout()), (!R.subscriberPrimary || U.fastPublish) && R.negotiate().catch((c) => {
						R.log.error(c);
					})), R.registerOnLineListener(), R.clientConfiguration = U.clientConfiguration, R.emit(EngineEvent.SignalConnected, U);
					let W = U.serverInfo;
					return W ||= {
						version: U.serverVersion,
						region: U.serverRegion
					}, R.log.info(`connected to Livekit Server ${Object.entries(W).map((c) => {
						let F = _slicedToArray(c, 2);
						return `${F[0]}: ${F[1]}`;
					}).join(", ")}`), {
						joinResponse: U,
						serverInfo: W
					};
				} catch (B) {
					if (B instanceof ConnectionError) {
						if (B.reason === ConnectionErrorReason.ServerUnreachable) {
							if (R.log.warn(`Couldn't connect to server, attempt ${R.joinAttempts} of ${R.maxJoinAttempts}`), R.joinAttempts < R.maxJoinAttempts) return R.join(c, F, I, L, z);
						} else if (B.reason === ConnectionErrorReason.ServiceNotFound) return R.log.warn(`Initial connection failed: ${B.message} – Retrying`), R.pcManager && (R.pcManager.onStateChange = void 0, yield R.cleanupPeerConnections()), R.join(c, F, I, L, !0);
					}
					throw B;
				}
			}();
		});
	}
	close(c) {
		return __awaiter(this, void 0, void 0, function* () {
			let F = yield this.closingLock.lock();
			if (this.isClosed) {
				F();
				return;
			}
			try {
				this._isClosed = !0, this.joinAttempts = 0, this.emit(EngineEvent.Closing), this.removeAllListeners(), this.deregisterOnLineListener(), this.clearPendingReconnect(), this.clearLostQualityTimeout(), this.cleanupLossyDataStats(), yield this.cleanupPeerConnections(), yield this.cleanupClient(c);
			} finally {
				F();
			}
		});
	}
	cleanupPeerConnections() {
		return __awaiter(this, void 0, void 0, function* () {
			this.dataChannels.teardown(), yield this.pcManager?.close(), this.pcManager = void 0, this.transportConnectingSince = void 0, this.reliableReceivedState.clear();
		});
	}
	cleanupLossyDataStats() {
		this.lossyChannel.stopThresholdTuning();
	}
	cleanupClient(c) {
		return __awaiter(this, void 0, void 0, function* () {
			yield this.client.close(!0, c), this.client.resetCallbacks();
			for (let c of Object.keys(this.pendingTrackResolvers)) this.pendingTrackResolvers[c].reject();
			this.pendingTrackResolvers = {};
		});
	}
	addTrack(c) {
		if (this.pendingTrackResolvers[c.cid]) throw new TrackInvalidError("a track with the same ID has already been published");
		return new Promise((F, I) => {
			let L = CriticalTimers.setTimeout(() => {
				delete this.pendingTrackResolvers[c.cid], I(ConnectionError.timeout("publication of local track timed out, no response from server"));
			}, 1e4);
			this.pendingTrackResolvers[c.cid] = {
				resolve: (c) => {
					CriticalTimers.clearTimeout(L), F(c);
				},
				reject: () => {
					CriticalTimers.clearTimeout(L), I(/* @__PURE__ */ Error("Cancelled publication by calling unpublish"));
				}
			}, this.client.sendAddTrack(c);
		});
	}
	removeTrack(c) {
		if (c.track && this.pendingTrackResolvers[c.track.id]) {
			let F = this.pendingTrackResolvers[c.track.id].reject;
			F && F(), delete this.pendingTrackResolvers[c.track.id];
		}
		try {
			return this.pcManager.removeTrack(c), !0;
		} catch (c) {
			this.log.warn("failed to remove track", { error: c });
		}
		return !1;
	}
	updateMuteStatus(c, F) {
		this.client.sendMuteTrack(c, F);
	}
	get dataSubscriberReadyState() {
		return this.dataChannelForKind(DataChannelKind.RELIABLE, !0)?.readyState;
	}
	getConnectedServerAddress() {
		return __awaiter(this, void 0, void 0, function* () {
			return this.pcManager?.getConnectedAddress();
		});
	}
	setRegionStrategy(c) {
		this.regionStrategy = c;
	}
	configure(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			if (!(this.pcManager && this.pcManager.currentState !== PCTransportState.NEW)) {
				if (c) {
					this.participantSid = c.participant?.sid;
					let I = this.makeRTCConfiguration(c);
					this.pcManager = new PCTransportManager(F ? "publisher-only" : c.subscriberPrimary ? "subscriber-primary" : "publisher-primary", this.loggerOptions, I);
				} else {
					let c = this.makeRTCConfiguration();
					this.pcManager = new PCTransportManager("publisher-only", this.loggerOptions, c);
				}
				this.emit(EngineEvent.TransportsCreated, this.pcManager.publisher, this.pcManager.subscriber), this.pcManager.onIceCandidate = (c, F) => {
					this.client.sendIceCandidate(c, F);
				}, this.pcManager.onPublisherOffer = (c, F) => {
					this.client.sendOffer(c, F);
				}, this.pcManager.onDataChannel = this.handleDataChannel, this.pcManager.onStateChange = (c, F, I) => __awaiter(this, void 0, void 0, function* () {
					if (this.log.debug(`primary PC state changed ${c}`), c === PCTransportState.CONNECTING ? this.transportConnectingSince = Date.now() : this.transportConnectingSince = void 0, [
						"closed",
						"disconnected",
						"failed"
					].includes(F) && (this.publisherConnectionPromise = void 0), c === PCTransportState.CONNECTED) {
						let c = this.pcState === PCState.New;
						this.pcState = PCState.Connected, c && this.emit(EngineEvent.Connected, this.latestJoinResponse);
					} else c === PCTransportState.FAILED && (this.pcState === PCState.Connected || this.pcState === PCState.Reconnecting) && (this.pcState = PCState.Disconnected, this.handleDisconnect("peerconnection failed", I === "failed" ? ReconnectReason.RR_SUBSCRIBER_FAILED : ReconnectReason.RR_PUBLISHER_FAILED));
					let L = this.client.isDisconnected || this.client.currentState === SignalConnectionState.RECONNECTING, R = [
						PCTransportState.FAILED,
						PCTransportState.CLOSING,
						PCTransportState.CLOSED
					].includes(c);
					L && R && !this._isClosed && this.emit(EngineEvent.Offline);
				}), this.pcManager.onTrack = (c) => {
					c.streams.length !== 0 && this.emit(EngineEvent.MediaTrackAdded, c.track, c.streams[0], c.receiver);
				};
			}
		});
	}
	setupSignalClientCallbacks() {
		this.client.onAnswer = (c, F, I) => __awaiter(this, void 0, void 0, function* () {
			this.pcManager && (this.log.debug("received server answer", {
				RTCSdpType: c.type,
				sdp: c.sdp,
				midToTrackId: I
			}), this.pcManager.mode === "publisher-only" && (this.midToTrackId = I), yield this.pcManager.setPublisherAnswer(c, F), this.emit(EngineEvent.RequestSubscribedCodecRefresh));
		}), this.client.onTrickle = (c, F) => {
			this.pcManager && (this.log.debug("got ICE candidate from peer", {
				candidate: c,
				target: F
			}), this.pcManager.addIceCandidate(c, F));
		}, this.client.onOffer = (c, F, I) => __awaiter(this, void 0, void 0, function* () {
			if (this.latestRemoteOfferId = F, !this.pcManager) return;
			this.midToTrackId = I;
			let L = yield this.pcManager.createSubscriberAnswerFromOffer(c, F);
			L && this.client.sendAnswer(L, F);
		}), this.client.onLocalTrackPublished = (c) => {
			if (this.log.debug("received trackPublishedResponse", {
				cid: c.cid,
				track: c.track?.sid
			}), !this.pendingTrackResolvers[c.cid]) {
				this.log.error(`missing track resolver for ${c.cid}`, { cid: c.cid });
				return;
			}
			let F = this.pendingTrackResolvers[c.cid].resolve;
			delete this.pendingTrackResolvers[c.cid], F(c.track);
		}, this.client.onLocalTrackUnpublished = (c) => {
			this.emit(EngineEvent.LocalTrackUnpublished, c);
		}, this.client.onLocalTrackSubscribed = (c) => {
			this.emit(EngineEvent.LocalTrackSubscribed, c);
		}, this.client.onTokenRefresh = (c) => {
			this.token = c, this.emit(EngineEvent.TokenRefreshed, c);
		}, this.client.onRemoteMuteChanged = (c, F) => {
			this.emit(EngineEvent.RemoteMute, c, F);
		}, this.client.onSubscribedQualityUpdate = (c) => {
			this.emit(EngineEvent.SubscribedQualityUpdate, c);
		}, this.client.onRoomMoved = (c) => {
			this.participantSid = c.participant?.sid, this.latestJoinResponse && (this.latestJoinResponse.room = c.room), this.emit(EngineEvent.RoomMoved, c);
		}, this.client.onMediaSectionsRequirement = (c) => {
			this.addMediaSections(c.numAudios, c.numVideos), this.negotiate().catch((c) => {
				this.log.error(c);
			});
		}, this.client.onPublishDataTrackResponse = (c) => {
			this.emit(EngineEvent.PublishDataTrackResponse, c);
		}, this.client.onUnPublishDataTrackResponse = (c) => {
			this.emit(EngineEvent.UnPublishDataTrackResponse, c);
		}, this.client.onDataTrackSubscriberHandles = (c) => {
			this.emit(EngineEvent.DataTrackSubscriberHandles, c);
		}, this.client.onClose = () => {
			this.handleDisconnect("signal", ReconnectReason.RR_SIGNAL_DISCONNECTED);
		}, this.client.onLeave = (c) => {
			switch (this.log.info(`client leave request received (action=${c?.action})`, { reason: c?.reason }), c.regions && (this.log.debug("updating regions"), this.emit(EngineEvent.ServerRegionsReported, c.regions)), c.action) {
				case LeaveRequest_Action.DISCONNECT:
					this.emit(EngineEvent.Disconnected, c?.reason), this.close(`server leave: ${DisconnectReason[c.reason] ?? c.reason}`);
					break;
				case LeaveRequest_Action.RECONNECT:
					this.fullReconnectOnNext = !0, this.handleDisconnect(leaveReconnect);
					break;
				case LeaveRequest_Action.RESUME: this.handleDisconnect(leaveReconnect);
			}
		};
	}
	makeRTCConfiguration(c) {
		let F = Object.assign({}, this.rtcConfig);
		if ((this.signalOpts?.e2eeEnabled || this.frameMetadataWorker && !shouldUseFrameMetadataScriptTransform()) && isInsertableStreamSupported() && (this.log.debug("E2EE - setting up transports with insertable streams"), F.encodedInsertableStreams = !0), F.sdpSemantics = "unified-plan", F.continualGatheringPolicy = "gather_continually", !c) return F;
		if (c.iceServers && !F.iceServers) {
			let I = [];
			c.iceServers.forEach((c) => {
				let F = { urls: c.urls };
				c.username && (F.username = c.username), c.credential && (F.credential = c.credential), I.push(F);
			}), F.iceServers = I;
		}
		return c.clientConfiguration && c.clientConfiguration.forceRelay === ClientConfigSetting.ENABLED && (F.iceTransportPolicy = "relay"), F;
	}
	applyInitialPublisherLayout() {
		this.createDataChannels(), isReactNative() || this.addMediaSections(initialMediaSectionsAudio, initialMediaSectionsVideo);
	}
	addMediaSections(c, F) {
		var I;
		let L = { direction: "recvonly" };
		for (let F = 0; F < c; F++) (I = this.pcManager) == null || I.addPublisherTransceiverOfKind("audio", L);
		let R = this.pcManager?.mode === "publisher-only";
		for (let c = 0; c < F; c++) {
			let c = this.pcManager?.addPublisherTransceiverOfKind("video", L);
			if (R && c) {
				let F = negotiateDependencyDescriptor(c);
				this.log.debug("dependency descriptor negotiated for received video", { negotiated: F });
			}
		}
	}
	createDataChannels() {
		this.pcManager && this.dataChannels.createPublisherChannels(this.pcManager);
	}
	decodeDataMessage(c) {
		return __awaiter(this, void 0, void 0, function* () {
			if (c.data instanceof ArrayBuffer) return new Uint8Array(c.data);
			if (c.data instanceof Blob) return new Uint8Array(yield c.data.arrayBuffer());
			this.log.error("unsupported data type", { data: c.data });
		});
	}
	createSender(c, F, I) {
		return __awaiter(this, void 0, void 0, function* () {
			let L;
			if (supportsTransceiver()) L = yield this.createTransceiverRTCRtpSender(c, F, I);
			else if (supportsAddTrack()) this.log.warn("using add-track fallback"), L = yield this.createRTCRtpSender(c.mediaStreamTrack);
			else throw new UnexpectedConnectionState("Required webRTC APIs not supported on this device");
			return this.setupFrameMetadataSender(L, F), L;
		});
	}
	createSimulcastSender(c, F, I, L) {
		return __awaiter(this, void 0, void 0, function* () {
			let R;
			if (supportsTransceiver()) R = yield this.createSimulcastTransceiverSender(c, F, I, L);
			else if (supportsAddTrack()) this.log.debug("using add-track fallback"), R = yield this.createRTCRtpSender(c.mediaStreamTrack);
			else throw new UnexpectedConnectionState("Cannot stream on this device");
			return R && this.setupFrameMetadataSender(R, I), R;
		});
	}
	get frameMetadataWorker() {
		return (this.options.frameMetadata ?? this.options.packetTrailer)?.worker;
	}
	setupFrameMetadataSender(c) {
		let F = arguments.length > 1 && arguments[1] !== void 0 ? arguments[1] : {}, I = this.frameMetadataWorker;
		if (!I || this.signalOpts?.e2eeEnabled) return;
		let L = F.frameMetadata ?? F.packetTrailer, R = hasFrameMetadataPublishOptions(L);
		if (shouldUseFrameMetadataScriptTransform()) {
			R && (c.transform = new RTCRtpScriptTransform(I, {
				kind: "encode",
				packetTrailer: L
			}));
			return;
		}
		if (!isFrameMetadataSupported(this.options.frameMetadata ?? this.options.packetTrailer) || !("createEncodedStreams" in c)) {
			R && this.log.warn("frame metadata transform not supported; skipping write", this.logContext);
			return;
		}
		let z = c.createEncodedStreams(), B = z.readable, V = z.writable;
		R ? I.postMessage({
			kind: "encode",
			data: {
				readableStream: B,
				writableStream: V,
				packetTrailer: L
			}
		}, [B, V]) : B.pipeTo(V);
	}
	createTransceiverRTCRtpSender(c, F, I) {
		return __awaiter(this, void 0, void 0, function* () {
			if (!this.pcManager) throw new UnexpectedConnectionState("publisher is closed");
			let L = [];
			c.mediaStream && L.push(c.mediaStream), isVideoTrack(c) && (c.codec = F.videoCodec);
			let R = {
				direction: "sendonly",
				streams: L
			};
			return I && (R.sendEncodings = I), (yield this.pcManager.addPublisherTransceiver(c.mediaStreamTrack, R)).sender;
		});
	}
	createSimulcastTransceiverSender(c, F, I, L) {
		return __awaiter(this, void 0, void 0, function* () {
			if (!this.pcManager) throw new UnexpectedConnectionState("publisher is closed");
			let R = { direction: "sendonly" };
			L && (R.sendEncodings = L);
			let z = yield this.pcManager.addPublisherTransceiver(F.mediaStreamTrack, R);
			if (I.videoCodec) return yield c.setSimulcastTrackSender(I.videoCodec, z.sender), z.sender;
		});
	}
	createRTCRtpSender(c) {
		return __awaiter(this, void 0, void 0, function* () {
			if (!this.pcManager) throw new UnexpectedConnectionState("publisher is closed");
			return this.pcManager.addPublisherTrack(c);
		});
	}
	handleLocalConnectionQuality(c) {
		if (!this.participantSid) return;
		let F = c.updates.find((c) => c.participantSid === this.participantSid);
		F && (F.quality === ConnectionQuality$1.LOST ? this.scheduleLostQualityReconnect() : this.clearLostQualityTimeout());
	}
	scheduleLostQualityReconnect() {
		this.lostQualityTimeout ||= CriticalTimers.setTimeout(() => {
			this.lostQualityTimeout = void 0, !(this._isClosed || this.pcState !== PCState.Connected || this.attemptingReconnect) && this.hasActivePublisherSenders() && (this.log.warn("local connection quality lost while publishing, triggering full reconnect", this.logContext), this.fullReconnectOnNext = !0, this.handleDisconnect("connection quality lost", ReconnectReason.RR_PUBLISHER_FAILED));
		}, connectionQualityLostTimeout);
	}
	clearLostQualityTimeout() {
		this.lostQualityTimeout &&= (CriticalTimers.clearTimeout(this.lostQualityTimeout), void 0);
	}
	hasActivePublisherSenders() {
		return this.pcManager?.publisher.getSenders().some((c) => !!c.track && c.track.readyState === "live") ?? !1;
	}
	reconnect() {
		let c = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : ReconnectReason.RR_UNKNOWN;
		this.fullReconnectOnNext = !0, this.handleDisconnect("reconcile", c);
	}
	attemptReconnect(c) {
		return __awaiter(this, void 0, void 0, function* () {
			if (this._isClosed) return;
			if (this.attemptingReconnect) {
				this.log.warn("already attempting reconnect, returning early");
				return;
			}
			this.clearLostQualityTimeout(), (this.clientConfiguration?.resumeConnection === ClientConfigSetting.DISABLED || (this.pcManager?.currentState ?? PCTransportState.NEW) === PCTransportState.NEW) && (this.fullReconnectOnNext = !0);
			let F = this.fullReconnectOnNext;
			this.fullReconnectOnNext = !1;
			let I = !1;
			try {
				this.attemptingReconnect = !0, F ? yield this.restartConnection() : yield this.resumeConnection(c), this.clearPendingReconnect(), I = !0;
			} catch (c) {
				this.reconnectAttempts += 1;
				let I = !0;
				c instanceof UnexpectedConnectionState ? (this.log.debug("received unrecoverable error", { error: c }), I = !1) : (F || !(c instanceof SignalReconnectError)) && (this.fullReconnectOnNext = !0), I ? this.handleDisconnect("reconnect", ReconnectReason.RR_UNKNOWN) : (this.log.info(`could not recover connection after ${this.reconnectAttempts} attempts, ${Date.now() - this.reconnectStart}ms. giving up`), this.emit(EngineEvent.Disconnected), yield this.close(`gave up reconnecting after ${this.reconnectAttempts} attempts, ${Date.now() - this.reconnectStart}ms`));
			} finally {
				this.attemptingReconnect = !1, I && this.fullReconnectOnNext && !this._isClosed && (this.log.debug("full reconnect requested during in-progress attempt, dispatching"), this.handleDisconnect("reconnect"));
			}
		});
	}
	getNextRetryDelay(c) {
		try {
			return this.reconnectPolicy.nextRetryDelayInMs(c);
		} catch (c) {
			this.log.warn("encountered error in reconnect policy", { error: c });
		}
		return null;
	}
	restartConnection(c) {
		return __awaiter(this, void 0, void 0, function* () {
			var F, I;
			try {
				if (!this.url || !this.token) throw new UnexpectedConnectionState("could not reconnect, url or token not saved");
				this.log.info(`reconnecting, attempt: ${this.reconnectAttempts}`), this.emit(EngineEvent.Restarting), this.client.isDisconnected || (yield this.client.sendLeave()), yield this.cleanupPeerConnections(), yield this.cleanupClient();
				let I;
				try {
					if (!this.signalOpts) throw this.log.warn("attempted connection restart, without signal options present"), new SignalReconnectError();
					I = (yield this.join(c ?? this.url, this.token, this.signalOpts, void 0, !this.options.singlePeerConnection)).joinResponse;
				} catch (c) {
					throw c instanceof ConnectionError && c.reason === ConnectionErrorReason.NotAllowed ? new UnexpectedConnectionState("could not reconnect, token might be expired") : new SignalReconnectError();
				}
				if (this.shouldFailNext) throw this.shouldFailNext = !1, Error("simulated failure");
				if (this.client.setReconnected(), this.emit(EngineEvent.SignalRestarted, I), yield this.waitForPCReconnected(), this.client.currentState !== SignalConnectionState.CONNECTED) throw new SignalReconnectError("Signal connection got severed during reconnect");
				(F = this.regionStrategy) == null || F.resetAttempts(), this.emit(EngineEvent.Restarted);
			} catch (c) {
				let F = yield this.regionStrategy?.getNextUrl();
				if (F) {
					yield this.restartConnection(F);
					return;
				} else throw (I = this.regionStrategy) == null || I.resetAttempts(), c;
			}
		});
	}
	resumeConnection(c) {
		return __awaiter(this, void 0, void 0, function* () {
			if (!this.url || !this.token) throw new UnexpectedConnectionState("could not reconnect, url or token not saved");
			if (!this.pcManager) throw new UnexpectedConnectionState("publisher and subscriber connections unset");
			this.log.info(`resuming signal connection, attempt ${this.reconnectAttempts}`), this.emit(EngineEvent.Resuming);
			let F;
			try {
				this.setupSignalClientCallbacks(), F = yield this.client.reconnect(this.url, this.token, this.participantSid, c);
			} catch (c) {
				let F = "";
				throw c instanceof Error && (F = c.message, this.log.error(c.message, { error: c })), c instanceof ConnectionError && c.reason === ConnectionErrorReason.NotAllowed ? new UnexpectedConnectionState("could not reconnect, token might be expired") : c instanceof ConnectionError && c.reason === ConnectionErrorReason.LeaveRequest ? c : new SignalReconnectError(F);
			}
			if (this.emit(EngineEvent.SignalResumed), F) {
				let c = this.makeRTCConfiguration(F);
				this.pcManager.updateConfiguration(c), this.latestJoinResponse && (this.latestJoinResponse.serverInfo = F.serverInfo);
			} else this.log.warn("Did not receive reconnect response");
			if (this.shouldFailNext) throw this.shouldFailNext = !1, Error("simulated failure");
			if (yield this.pcManager.triggerIceRestart(), yield this.waitForPCReconnected(), this.client.currentState !== SignalConnectionState.CONNECTED) throw new SignalReconnectError("Signal connection got severed during reconnect");
			this.client.setReconnected();
			let I = this.dataChannelForKind(DataChannelKind.RELIABLE);
			I?.readyState === "open" && I.id === null && this.createDataChannels(), F?.lastMessageSeq && this.resendReliableMessagesForResume(F.lastMessageSeq).catch((c) => {
				this.log.warn("failed to resend reliable messages after resume", Object.assign(Object.assign({}, this.logContext), { error: c }));
			}), this.emit(EngineEvent.Resumed);
		});
	}
	waitForPCInitialConnection(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			if (!this.pcManager) throw new UnexpectedConnectionState("PC manager is closed");
			yield this.pcManager.ensurePCTransportConnection(F, c);
		});
	}
	waitForPCReconnected() {
		return __awaiter(this, void 0, void 0, function* () {
			this.pcState = PCState.Reconnecting, this.log.debug("waiting for peer connection to reconnect");
			try {
				if (yield sleep(minReconnectWait), !this.pcManager) throw new UnexpectedConnectionState("PC manager is closed");
				yield this.pcManager.ensurePCTransportConnection(void 0, this.peerConnectionTimeout), this.pcState = PCState.Connected;
			} catch (c) {
				throw this.pcState = PCState.Disconnected, ConnectionError.internal(`could not establish PC connection, ${c.message}`);
			}
		});
	}
	publishRpcAck(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			let I = new DataPacket({
				destinationIdentities: [c],
				kind: DataPacket_Kind.RELIABLE,
				value: {
					case: "rpcAck",
					value: new RpcAck({ requestId: F })
				}
			});
			yield this.sendDataPacket(I, DataChannelKind.RELIABLE);
		});
	}
	sendDataPacket(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			if (yield this.ensurePublisherConnected(F), this.e2eeManager && this.e2eeManager.isDataChannelEncryptionEnabled) {
				let F = asEncryptablePacket(c);
				if (F) {
					let I = yield this.e2eeManager.encryptData(F.toBinary());
					c.value = {
						case: "encryptedPacket",
						value: new EncryptedPacket({
							encryptedValue: I.payload,
							iv: I.iv,
							keyIndex: I.keyIndex
						})
					};
				}
			}
			F === DataChannelKind.RELIABLE && (c.sequence = this.reliableChannel.nextSequence());
			let I = c.toBinary(), L = Math.min(this.pcManager?.getMaxPublisherMessageSize() ?? DEFAULT_MAX_MESSAGE_SIZE, DEFAULT_MAX_MESSAGE_SIZE);
			if (L !== void 0 && L !== 0 && I.byteLength > L) throw new PublishDataError(`cannot publish data packet larger than ${L} bytes (got ${I.byteLength})`);
			F === DataChannelKind.RELIABLE ? yield this.reliableChannel.send(I, c.sequence) : yield this.lossyChannel.send(I);
		});
	}
	sendDataTrackFrame(c) {
		return __awaiter(this, void 0, void 0, function* () {
			yield this.ensurePublisherConnected(DataChannelKind.DATA_TRACK_LOSSY), yield this.dataTrackChannel.send(c);
		});
	}
	resendReliableMessagesForResume(c) {
		return __awaiter(this, void 0, void 0, function* () {
			yield this.ensurePublisherConnected(DataChannelKind.RELIABLE), yield this.reliableChannel.replay(c);
		});
	}
	flowControlFor(c) {
		return this.dataChannels.channelFor(c);
	}
	waitForBufferHeadroom(c) {
		return __awaiter(this, void 0, void 0, function* () {
			return this.flowControlFor(c).waitForHeadroomWithLock();
		});
	}
	ensureDataTransportConnected(c) {
		return __awaiter(this, arguments, void 0, function(c) {
			var F = this;
			let I = arguments.length > 1 && arguments[1] !== void 0 ? arguments[1] : this.subscriberPrimary;
			return function* () {
				if (!F.pcManager) throw new UnexpectedConnectionState("PC manager is closed");
				let L = I ? F.pcManager.subscriber : F.pcManager.publisher, R = I ? "Subscriber" : "Publisher";
				if (!L) throw ConnectionError.internal(`${R} connection not set`);
				let z = !1;
				if (!I && !F.dataChannelForKind(c, I) && (F.createDataChannels(), z = !0), !z && !I && !F.pcManager.publisher.isICEConnected && F.pcManager.publisher.getICEConnectionState() !== "checking" && (z = !0), z && F.negotiate().catch((c) => {
					F.log.error(c);
				}), F.dataChannelForKind(c, I)?.readyState === "open") return;
				let B = (/* @__PURE__ */ new Date()).getTime() + F.peerConnectionTimeout;
				for (; (/* @__PURE__ */ new Date()).getTime() < B;) {
					if (L.isICEConnected && F.dataChannelForKind(c, I)?.readyState === "open") return;
					yield sleep(50);
				}
				throw ConnectionError.internal(`could not establish ${R} connection, state: ${L.getICEConnectionState()}`);
			}();
		});
	}
	ensurePublisherConnected(c) {
		return __awaiter(this, void 0, void 0, function* () {
			this.publisherConnectionPromise ||= this.ensureDataTransportConnected(c, !1), yield this.publisherConnectionPromise;
		});
	}
	verifyTransport() {
		if (!this.pcManager) return !1;
		let c = this.pcManager.currentState;
		return ![PCTransportState.CONNECTING, PCTransportState.CONNECTED].includes(c) || !this.client.ws || this.client.ws.readyState === WebSocket.CLOSED ? !1 : c === PCTransportState.CONNECTING && this.transportConnectingSince !== void 0 && Date.now() - this.transportConnectingSince > this.peerConnectionTimeout ? (this.log.warn("transport stuck in connecting state", this.logContext), !1) : !0;
	}
	negotiate() {
		return __awaiter(this, void 0, void 0, function* () {
			return new TypedPromise((c, F) => __awaiter(this, void 0, void 0, function* () {
				if (!this.pcManager) {
					F(new NegotiationError("PC manager is closed"));
					return;
				}
				this.pcManager.requirePublisher(), this.pcManager.publisher.getTransceivers().length == 0 && !this.dataChannels.hasPublisherChannels && this.createDataChannels();
				let I = new AbortController(), L = () => {
					I.abort(), this.log.debug("engine disconnected while negotiation was ongoing"), c();
				};
				this.isClosed && F(new NegotiationError("cannot negotiate on closed engine")), this.pendingNegotiationAborts.add(L), this.pcManager.publisher.off(PCEvents.RTPVideoPayloadTypes, this.onRtpMapAvailable), this.pcManager.publisher.once(PCEvents.RTPVideoPayloadTypes, this.onRtpMapAvailable);
				try {
					yield this.pcManager.negotiate(I), c();
				} catch (L) {
					if (I.signal.aborted) {
						c();
						return;
					}
					L instanceof NegotiationError && (this.fullReconnectOnNext = !0), this.handleDisconnect("negotiation", ReconnectReason.RR_UNKNOWN), L instanceof Error ? F(L) : F(Error(String(L)));
				} finally {
					this.pendingNegotiationAborts.delete(L);
				}
			}));
		});
	}
	dataChannelForKind(c, F) {
		return this.dataChannels.getHandle(c, F);
	}
	sendSyncState(c, F, I) {
		if (!this.pcManager) {
			this.log.warn("sync state cannot be sent without peer connection setup");
			return;
		}
		let L = this.pcManager.publisher.getLocalDescription(), R = this.pcManager.publisher.getRemoteDescription(), z = this.pcManager.subscriber?.getRemoteDescription(), B = this.pcManager.subscriber?.getLocalDescription(), V = this.signalOpts?.autoSubscribe ?? !0, H = [], U = [];
		c.forEach((c) => {
			c.isDesired !== V && H.push(c.trackSid), c.isEnabled || U.push(c.trackSid);
		}), this.client.sendSyncState(new SyncState({
			answer: this.pcManager.mode === "publisher-only" ? R ? toProtoSessionDescription({
				sdp: R.sdp,
				type: R.type
			}) : void 0 : B ? toProtoSessionDescription({
				sdp: B.sdp,
				type: B.type
			}) : void 0,
			offer: this.pcManager.mode === "publisher-only" ? L ? toProtoSessionDescription({
				sdp: L.sdp,
				type: L.type
			}) : void 0 : z ? toProtoSessionDescription({
				sdp: z.sdp,
				type: z.type
			}) : void 0,
			subscription: new UpdateSubscription({
				trackSids: H,
				subscribe: !V,
				participantTracks: []
			}),
			publishTracks: getTrackPublicationInfo(F),
			dataChannels: this.dataChannelsInfo(),
			trackSidsDisabled: U,
			datachannelReceiveStates: this.reliableReceivedState.map((c, F) => new DataChannelReceiveState({
				publisherSid: F,
				lastSeq: c
			})),
			publishDataTracks: I.map((c) => new PublishDataTrackResponse({ info: DataTrackInfo.toProtobuf(c) }))
		}));
	}
	failNext() {
		this.shouldFailNext = !0;
	}
	failNextV1Path() {
		this.shouldFailOnV1Path = !0;
	}
	dataChannelsInfo() {
		let c = [], F = (F, I) => {
			F?.id !== void 0 && F.id !== null && c.push(new DataChannelInfo({
				label: F.label,
				id: F.id,
				target: I
			}));
		};
		return F(this.dataChannelForKind(DataChannelKind.LOSSY), SignalTarget.PUBLISHER), F(this.dataChannelForKind(DataChannelKind.RELIABLE), SignalTarget.PUBLISHER), F(this.dataChannelForKind(DataChannelKind.LOSSY, !0), SignalTarget.SUBSCRIBER), F(this.dataChannelForKind(DataChannelKind.RELIABLE, !0), SignalTarget.SUBSCRIBER), c;
	}
	clearReconnectTimeout() {
		this.reconnectTimeout && CriticalTimers.clearTimeout(this.reconnectTimeout);
	}
	clearPendingReconnect() {
		this.clearReconnectTimeout(), this.reconnectAttempts = 0;
	}
	registerOnLineListener() {
		isWeb() && (window.addEventListener("online", this.handleBrowserOnLine), window.addEventListener("offline", this.handleBrowserOffline));
	}
	deregisterOnLineListener() {
		isWeb() && (window.removeEventListener("online", this.handleBrowserOnLine), window.removeEventListener("offline", this.handleBrowserOffline));
	}
	getTrackIdForReceiver(c) {
		let F = this.pcManager?.getMidForReceiver(c);
		if (F) {
			let c = Object.entries(this.midToTrackId).find((c) => _slicedToArray(c, 1)[0] === F);
			if (c) return c[1];
		}
	}
};
function applyUserDataCompat(c, F) {
	let I = c.participantIdentity ? c.participantIdentity : F.participantIdentity;
	c.participantIdentity = I, F.participantIdentity = I;
	let L = c.destinationIdentities.length === 0 ? F.destinationIdentities : c.destinationIdentities;
	c.destinationIdentities = L, F.destinationIdentities = L;
}
var log$4 = getLogger(LoggerNames.Region), DEFAULT_MAX_AGE_MS = 5e3, STOP_REFETCH_DELAY_MS = 3e4, RegionUrlProvider = class c {
	static fetchRegionSettings(F, I, L) {
		return __awaiter(this, void 0, void 0, function* () {
			let R = yield c.fetchLock.lock();
			try {
				let c = yield fetch(`${getCloudConfigUrl(F)}/regions`, {
					headers: { authorization: `Bearer ${I}` },
					signal: L
				});
				if (c.ok) {
					let F = extractMaxAgeFromRequestHeaders(c.headers), I = F ? F * 1e3 : DEFAULT_MAX_AGE_MS;
					return {
						regionSettings: yield c.json(),
						updatedAtInMs: Date.now(),
						maxAgeInMs: I
					};
				} else if (c.status === 401) throw ConnectionError.notAllowed(`Could not fetch region settings: ${c.statusText}`, c.status);
				else throw ConnectionError.internal(`Could not fetch region settings: ${c.statusText}`);
			} catch (c) {
				throw c instanceof ConnectionError ? c : L?.aborted ? ConnectionError.cancelled("Region fetching was aborted") : ConnectionError.serverUnreachable(`Could not fetch region settings, ${c instanceof Error ? `${c.name}: ${c.message}` : c}`);
			} finally {
				R();
			}
		});
	}
	static scheduleRefetch(F, I, L) {
		return __awaiter(this, void 0, void 0, function* () {
			let R = c.settingsTimeouts.get(F.hostname);
			clearTimeout(R), c.settingsTimeouts.set(F.hostname, setTimeout(() => __awaiter(this, void 0, void 0, function* () {
				try {
					let L = yield c.fetchRegionSettings(F, I);
					c.updateCachedRegionSettings(F, I, L);
				} catch (R) {
					if (R instanceof ConnectionError && R.reason === ConnectionErrorReason.NotAllowed) {
						log$4.debug("token is not valid, cancelling auto region refresh");
						return;
					}
					log$4.debug("auto refetching of region settings failed", { error: R }), c.scheduleRefetch(F, I, L);
				}
			}), L));
		});
	}
	static updateCachedRegionSettings(F, I, L) {
		c.cache.set(F.hostname, L), c.scheduleRefetch(F, I, L.maxAgeInMs);
	}
	static stopRefetch(F) {
		let I = c.settingsTimeouts.get(F);
		I && (clearTimeout(I), c.settingsTimeouts.delete(F));
	}
	static scheduleCleanup(F) {
		let I = c.connectionTrackers.get(F);
		I && (I.cleanupTimeout && clearTimeout(I.cleanupTimeout), I.cleanupTimeout = setTimeout(() => {
			let I = c.connectionTrackers.get(F);
			I && I.connectionCount === 0 && (log$4.debug("stopping region refetch after disconnect delay", { hostname: F }), c.stopRefetch(F)), I && (I.cleanupTimeout = void 0);
		}, STOP_REFETCH_DELAY_MS));
	}
	static cancelCleanup(F) {
		let I = c.connectionTrackers.get(F);
		I?.cleanupTimeout && (clearTimeout(I.cleanupTimeout), I.cleanupTimeout = void 0);
	}
	notifyConnected() {
		let F = this.serverUrl.hostname, I = c.connectionTrackers.get(F);
		I || (I = { connectionCount: 0 }, c.connectionTrackers.set(F, I)), I.connectionCount++, c.cancelCleanup(F);
	}
	notifyDisconnected() {
		let F = this.serverUrl.hostname, I = c.connectionTrackers.get(F);
		I && (I.connectionCount = Math.max(0, I.connectionCount - 1), I.connectionCount === 0 && c.scheduleCleanup(F));
	}
	constructor(c, F) {
		this.attemptedRegions = [], this.serverUrl = new URL(c), this.token = F;
	}
	updateToken(F) {
		this.token = F;
		let I = this.getServerUrl(), L = c.cache.get(I.hostname);
		c.scheduleRefetch(this.serverUrl, this.token, L?.maxAgeInMs ?? DEFAULT_MAX_AGE_MS);
	}
	isCloud() {
		return isCloud(this.serverUrl);
	}
	getServerUrl() {
		return this.serverUrl;
	}
	fetchRegionSettings(F) {
		return __awaiter(this, void 0, void 0, function* () {
			return c.fetchRegionSettings(this.serverUrl, this.token, F);
		});
	}
	getNextBestRegionUrl(F) {
		return __awaiter(this, void 0, void 0, function* () {
			if (!this.isCloud()) throw Error("region availability is only supported for LiveKit Cloud domains");
			let I = c.cache.get(this.serverUrl.hostname);
			(!I || Date.now() - I.updatedAtInMs > I.maxAgeInMs) && (I = yield this.fetchRegionSettings(F), c.updateCachedRegionSettings(this.serverUrl, this.token, I));
			let L = I.regionSettings.regions.filter((c) => !this.attemptedRegions.find((F) => F.url === c.url));
			if (L.length > 0) {
				let c = L[0];
				return this.attemptedRegions.push(c), log$4.info(`switching to region: ${c.region}`, { region: c.region }), c.url;
			} else return null;
		});
	}
	resetAttempts() {
		this.attemptedRegions = [];
	}
	setServerReportedRegions(F) {
		c.updateCachedRegionSettings(this.serverUrl, this.token, F);
	}
};
RegionUrlProvider.cache = /* @__PURE__ */ new Map(), RegionUrlProvider.settingsTimeouts = /* @__PURE__ */ new Map(), RegionUrlProvider.connectionTrackers = /* @__PURE__ */ new Map(), RegionUrlProvider.fetchLock = new _();
function getCloudConfigUrl(c) {
	return `${c.protocol.replace("ws", "http")}//${c.host}/settings`;
}
function deflateRawTransform() {
	return new CompressionStream("deflate-raw");
}
function inflateRawTransform() {
	return new DecompressionStream("deflate-raw");
}
function deflateRawDecompress(c, F) {
	return __awaiter(this, void 0, void 0, function* () {
		let I = new DecompressionStream("deflate-raw"), L = I.writable.getWriter();
		return L.write(c).catch(() => {}), L.close().catch(() => {}), collect(I.readable, F);
	});
}
function collect(c, F) {
	return __awaiter(this, void 0, void 0, function* () {
		let I = c.getReader(), L = [], R = 0;
		for (;;) {
			let c = yield I.read(), z = c.done, B = c.value;
			if (z) break;
			if (L.push(B), R += B.byteLength, typeof F == "number" && R > F) throw yield I.cancel(), new DataStreamError(`Decompressed payload exceeds the maximum payload size of ${F} bytes`, DataStreamErrorReason.PayloadTooLarge);
		}
		let z = new Uint8Array(R), B = 0;
		for (let c of L) z.set(c, B), B += c.byteLength;
		return z;
	});
}
var STREAM_CHUNK_SIZE_BYTES = 15e3, DEFAULT_MAX_PAYLOAD_BYTE_LENGTH = 5e9, BaseStreamReader = class {
	get info() {
		return this._info;
	}
	validateBytesReceived() {
		let c = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : !1;
		if (!(typeof this.totalByteSize != "number" || this.totalByteSize === 0)) {
			if (c && this.bytesReceived < this.totalByteSize) throw new DataStreamError(`Not enough chunk(s) received - expected ${this.totalByteSize} bytes of data total, only received ${this.bytesReceived} bytes`, DataStreamErrorReason.Incomplete);
			if (this.bytesReceived > this.totalByteSize) throw new DataStreamError(`Extra chunk(s) received - expected ${this.totalByteSize} bytes of data total, received ${this.bytesReceived} bytes`, DataStreamErrorReason.LengthExceeded);
		}
	}
	constructor(c, F, I) {
		this.reader = F, this.totalByteSize = I, this._info = c, this.bytesReceived = 0;
	}
	handleChunkReceived(c) {
		var F;
		this.bytesReceived += c.content.byteLength, this.validateBytesReceived();
		let I = this.totalByteSize ? this.bytesReceived / this.totalByteSize : void 0;
		(F = this.onProgress) == null || F.call(this, I);
	}
}, ByteStreamReader = class extends BaseStreamReader {
	[Symbol.asyncIterator]() {
		let c = this.reader.getReader();
		c.closed.catch(() => {});
		let F = () => {
			c.releaseLock(), this.signal = void 0;
		};
		return {
			next: () => __awaiter(this, void 0, void 0, function* () {
				var I;
				try {
					let F = this.signal;
					if (F?.aborted) throw F.reason;
					let L = yield new Promise((I, L) => {
						if (F) {
							let R = () => L(F.reason);
							F.addEventListener("abort", R, { once: !0 }), c.read().then(I, L).finally(() => {
								F.removeEventListener("abort", R);
							});
						} else c.read().then(I, L);
					});
					return L.done ? (this.validateBytesReceived(!0), typeof this.totalByteSize == "number" && ((I = this.onProgress) == null || I.call(this, 1)), {
						done: !0,
						value: void 0
					}) : (this.handleChunkReceived(L.value), {
						done: !1,
						value: L.value.content
					});
				} catch (c) {
					throw F(), c;
				}
			}),
			return() {
				return __awaiter(this, void 0, void 0, function* () {
					return F(), {
						done: !0,
						value: void 0
					};
				});
			}
		};
	}
	withAbortSignal(c) {
		return this.signal = c, this;
	}
	readAll() {
		return __awaiter(this, arguments, void 0, function() {
			var c = this;
			let F = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : {};
			return function* () {
				var I, L, R, z;
				let B = /* @__PURE__ */ new Set(), V = F.signal ? c.withAbortSignal(F.signal) : c;
				try {
					for (var H = !0, U = __asyncValues(V), W; W = yield U.next(), I = W.done, !I; H = !0) {
						z = W.value, H = !1;
						let c = z;
						B.add(c);
					}
				} catch (c) {
					L = { error: c };
				} finally {
					try {
						!H && !I && (R = U.return) && (yield R.call(U));
					} finally {
						if (L) throw L.error;
					}
				}
				return Array.from(B);
			}();
		});
	}
}, TextStreamReader = class extends BaseStreamReader {
	[Symbol.asyncIterator]() {
		let c = this.reader.getReader();
		c.closed.catch(() => {});
		let F = new TextDecoder("utf-8"), I = this.signal, L = () => {
			c.releaseLock(), this.signal = void 0;
		};
		return {
			next: () => __awaiter(this, void 0, void 0, function* () {
				var R;
				try {
					if (I?.aborted) throw I.reason;
					let L = yield new Promise((F, L) => {
						if (I) {
							let R = () => L(I.reason);
							I.addEventListener("abort", R, { once: !0 }), c.read().then(F, L).finally(() => {
								I.removeEventListener("abort", R);
							});
						} else c.read().then(F, L);
					});
					if (L.done) return this.validateBytesReceived(!0), typeof this.totalByteSize == "number" && ((R = this.onProgress) == null || R.call(this, 1)), {
						done: !0,
						value: void 0
					};
					{
						this.handleChunkReceived(L.value);
						let c;
						try {
							c = F.decode(L.value.content);
						} catch (c) {
							throw new DataStreamError(`Cannot decode datastream chunk ${L.value.chunkIndex} as text: ${c}`, DataStreamErrorReason.DecodeFailed);
						}
						return {
							done: !1,
							value: c
						};
					}
				} catch (c) {
					throw L(), c;
				}
			}),
			return() {
				return __awaiter(this, void 0, void 0, function* () {
					return L(), {
						done: !0,
						value: void 0
					};
				});
			}
		};
	}
	withAbortSignal(c) {
		return this.signal = c, this;
	}
	readAll() {
		return __awaiter(this, arguments, void 0, function() {
			var c = this;
			let F = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : {};
			return function* () {
				var I, L, R, z;
				let B = "", V = F.signal ? c.withAbortSignal(F.signal) : c;
				try {
					for (var H = !0, U = __asyncValues(V), W; W = yield U.next(), I = W.done, !I; H = !0) z = W.value, H = !1, B += z;
				} catch (c) {
					L = { error: c };
				} finally {
					try {
						!H && !I && (R = U.return) && (yield R.call(U));
					} finally {
						if (L) throw L.error;
					}
				}
				return B;
			}();
		});
	}
}, IncomingDataStreamManager = class {
	constructor() {
		let c = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : DEFAULT_MAX_PAYLOAD_BYTE_LENGTH;
		this.log = livekitLogger, this.byteStreamControllers = /* @__PURE__ */ new Map(), this.textStreamControllers = /* @__PURE__ */ new Map(), this.byteStreamHandlers = /* @__PURE__ */ new Map(), this.textStreamHandlers = /* @__PURE__ */ new Map(), this.isConnected = !1, this.bufferedPackets = [], this.maxPayloadByteLength = c;
	}
	setConnected(c) {
		this.isConnected = c, c && this.flushBufferedPackets();
	}
	flushBufferedPackets() {
		let c = this.bufferedPackets;
		this.bufferedPackets = [];
		for (let F of c) {
			let c = F.packet, I = F.encryptionType;
			this.handleDataStreamPacket(c, I);
		}
	}
	registerTextStreamHandler(c, F) {
		if (this.textStreamHandlers.has(c)) throw new DataStreamError(`A text stream handler for topic "${c}" has already been set.`, DataStreamErrorReason.HandlerAlreadyRegistered);
		this.textStreamHandlers.set(c, F);
	}
	unregisterTextStreamHandler(c) {
		this.textStreamHandlers.delete(c);
	}
	registerByteStreamHandler(c, F) {
		if (this.byteStreamHandlers.has(c)) throw new DataStreamError(`A byte stream handler for topic "${c}" has already been set.`, DataStreamErrorReason.HandlerAlreadyRegistered);
		this.byteStreamHandlers.set(c, F);
	}
	unregisterByteStreamHandler(c) {
		this.byteStreamHandlers.delete(c);
	}
	clearControllers() {
		this.byteStreamControllers.clear(), this.textStreamControllers.clear(), this.bufferedPackets = [];
	}
	validateParticipantHasNoActiveDataStreams(c) {
		let F = Array.from(this.textStreamControllers.entries()).filter((F) => F[1].sendingParticipantIdentity === c), I = Array.from(this.byteStreamControllers.entries()).filter((F) => F[1].sendingParticipantIdentity === c);
		if (F.length > 0 || I.length > 0) {
			let z = new DataStreamError(`Participant ${c} unexpectedly disconnected in the middle of sending data`, DataStreamErrorReason.AbnormalEnd);
			for (let c of I) {
				var L = _slicedToArray(c, 2);
				let F = L[0];
				L[1].controller.error(z), this.byteStreamControllers.delete(F);
			}
			for (let c of F) {
				var R = _slicedToArray(c, 2);
				let F = R[0];
				R[1].controller.error(z), this.textStreamControllers.delete(F);
			}
		}
	}
	handleDataStreamPacket(c, F) {
		if (!this.isConnected) {
			this.bufferedPackets.push({
				packet: c,
				encryptionType: F
			});
			return;
		}
		switch (c.value.case) {
			case "streamHeader": return this.handleStreamHeader(c.value.value, c.participantIdentity, F);
			case "streamChunk": return this.handleStreamChunk(c.value.value, F);
			case "streamTrailer": return this.handleStreamTrailer(c.value.value, F);
			default: throw Error(`DataPacket of value "${c.value.case}" is not data stream related!`);
		}
	}
	handleStreamHeader(c, F, I) {
		switch (c.contentHeader.case) {
			case "byteHeader": {
				let L = this.byteStreamHandlers.get(c.topic);
				if (!L) {
					this.log.debug("ignoring incoming byte stream due to no handler for topic", c.topic);
					return;
				}
				let R, z = {
					id: c.streamId,
					name: c.contentHeader.value.name ?? "unknown",
					mimeType: c.mimeType,
					size: c.totalLength ? Number(c.totalLength) : void 0,
					topic: c.topic,
					timestamp: bigIntToNumber(c.timestamp),
					attributes: c.attributes,
					encryptionType: I
				}, B;
				switch (c.compression) {
					case DataStream_CompressionType.DEFLATE_RAW:
						if (!isDeflateRawCompressionSupported()) {
							livekitLogger.warn(`Data stream ${c.streamId} received with deflate-raw compression, but this browser does not support deflate-raw decompression. Dropping...`);
							return;
						}
						B = !0;
						break;
					case DataStream_CompressionType.NONE:
						B = !1;
						break;
					default:
						livekitLogger.warn(`Data stream ${c.streamId} received with unknown compression type ${c.compression}, dropping...`);
						return;
				}
				let V = c.inlineContent;
				if (V !== void 0) {
					L(new ByteStreamReader(z, createInlineStream(c.streamId, B ? deflateRawDecompress(V, this.maxPayloadByteLength) : V), bigIntToNumber(c.totalLength)), { identity: F });
					return;
				}
				let H = new ReadableStream({ start: (I) => {
					if (R = I, this.byteStreamControllers.has(c.streamId)) throw new DataStreamError(`A data stream read is already in progress for a stream with id ${c.streamId}.`, DataStreamErrorReason.AlreadyOpened);
					this.byteStreamControllers.set(c.streamId, {
						info: z,
						controller: R,
						startTime: Date.now(),
						sendingParticipantIdentity: F
					});
				} });
				L(new ByteStreamReader(z, B ? inflateRawByteChunkStream(H, c.streamId, this.maxPayloadByteLength) : H.pipeThrough(ensureOrderedChunks(c.streamId)), bigIntToNumber(c.totalLength)), { identity: F });
				return;
			}
			case "textHeader": {
				let L = this.textStreamHandlers.get(c.topic);
				if (!L) {
					this.log.debug("ignoring incoming text stream due to no handler for topic", c.topic);
					return;
				}
				let R, z = {
					id: c.streamId,
					mimeType: c.mimeType,
					size: c.totalLength ? Number(c.totalLength) : void 0,
					topic: c.topic,
					timestamp: Number(c.timestamp),
					attributes: c.attributes,
					encryptionType: I,
					attachedStreamIds: c.contentHeader.value.attachedStreamIds
				}, B;
				switch (c.compression) {
					case DataStream_CompressionType.DEFLATE_RAW:
						if (!isDeflateRawCompressionSupported()) {
							livekitLogger.warn(`Data stream ${c.streamId} received with deflate-raw compression, but this browser does not support deflate-raw decompression. Dropping...`);
							return;
						}
						B = !0;
						break;
					case DataStream_CompressionType.NONE:
						B = !1;
						break;
					default:
						livekitLogger.warn(`Data stream ${c.streamId} received with unknown compression type ${c.compression}, dropping...`);
						return;
				}
				let V = c.inlineContent;
				if (V !== void 0) {
					let I = B ? deflateRawDecompress(V, this.maxPayloadByteLength) : V;
					L(new TextStreamReader(z, createInlineStream(c.streamId, I), bigIntToNumber(c.totalLength)), { identity: F });
					return;
				}
				let H = new ReadableStream({ start: (I) => {
					if (R = I, this.textStreamControllers.has(c.streamId)) throw new DataStreamError(`A data stream read is already in progress for a stream with id ${c.streamId}.`, DataStreamErrorReason.AlreadyOpened);
					this.textStreamControllers.set(c.streamId, {
						info: z,
						controller: R,
						startTime: Date.now(),
						sendingParticipantIdentity: F
					});
				} });
				L(new TextStreamReader(z, B ? inflateRawChunkStream(H, c.streamId, this.maxPayloadByteLength) : H.pipeThrough(ensureOrderedChunks(c.streamId)), bigIntToNumber(c.totalLength)), { identity: F });
				return;
			}
		}
	}
	handleStreamChunk(c, F) {
		let I = this.byteStreamControllers.get(c.streamId);
		I && (I.info.encryptionType === F ? I.controller.enqueue(c) : (I.controller.error(new DataStreamError(`Encryption type mismatch for stream ${c.streamId}. Expected ${F}, got ${I.info.encryptionType}`, DataStreamErrorReason.EncryptionTypeMismatch)), this.byteStreamControllers.delete(c.streamId)));
		let L = this.textStreamControllers.get(c.streamId);
		L && (L.info.encryptionType === F ? L.controller.enqueue(c) : (L.controller.error(new DataStreamError(`Encryption type mismatch for stream ${c.streamId}. Expected ${F}, got ${L.info.encryptionType}`, DataStreamErrorReason.EncryptionTypeMismatch)), this.textStreamControllers.delete(c.streamId)));
	}
	handleStreamTrailer(c, F) {
		let I = this.textStreamControllers.get(c.streamId);
		I && (I.info.encryptionType === F ? (I.info.attributes = Object.assign(Object.assign({}, I.info.attributes), c.attributes), c.reason ? I.controller.error(new DataStreamError(`Data stream ${c.streamId} closed abnormally: ${c.reason}`, DataStreamErrorReason.AbnormalEnd)) : I.controller.close()) : I.controller.error(new DataStreamError(`Encryption type mismatch for stream ${c.streamId}. Expected ${F}, got ${I.info.encryptionType}`, DataStreamErrorReason.EncryptionTypeMismatch)), this.textStreamControllers.delete(c.streamId));
		let L = this.byteStreamControllers.get(c.streamId);
		L && (L.info.encryptionType === F ? (L.info.attributes = Object.assign(Object.assign({}, L.info.attributes), c.attributes), c.reason ? L.controller.error(new DataStreamError(`Data stream ${c.streamId} closed abnormally: ${c.reason}`, DataStreamErrorReason.AbnormalEnd)) : L.controller.close()) : L.controller.error(new DataStreamError(`Encryption type mismatch for stream ${c.streamId}. Expected ${F}, got ${L.info.encryptionType}`, DataStreamErrorReason.EncryptionTypeMismatch)), this.byteStreamControllers.delete(c.streamId));
	}
};
function createInlineStream(c, F) {
	return new ReadableStream({ start: (I) => __awaiter(this, void 0, void 0, function* () {
		let L = yield F;
		I.enqueue(new DataStream_Chunk({
			streamId: c,
			chunkIndex: BigInt(0),
			content: L
		})), I.close();
	}) });
}
function ensureOrderedChunks(c) {
	let F = -1;
	return new TransformStream({ transform: (I, L) => {
		let R = bigIntToNumber(I.chunkIndex);
		if (R <= F) {
			livekitLogger.warn(`ignoring duplicate chunk ${R} ${I.version > 0 ? `(version ${I.version})` : ""} for data stream ${c} (last processed: ${F})`);
			return;
		}
		if (R > F + 1) throw new DataStreamError(`Missing chunk(s) ${F + 1}..${R - 1} for data stream ${c} - cannot reassemble payload`, DataStreamErrorReason.Incomplete);
		F = R, I.content.length !== 0 && L.enqueue(I);
	} });
}
function chunksToBytes() {
	return new TransformStream({ transform: (c, F) => {
		F.enqueue(c.content);
	} });
}
function bytesToChunks(c) {
	let F = 0;
	return new TransformStream({ transform: (I, L) => {
		I.byteLength > 0 && (L.enqueue(new DataStream_Chunk({
			streamId: c,
			chunkIndex: numberToBigInt(F),
			content: I
		})), F += 1);
	} });
}
function bytesToDecodedUtf8(c) {
	let F = new TextDecoder("utf-8"), I = new TextEncoder(), L = 0, R = (I) => {
		try {
			return I ? F.decode(I, { stream: !0 }) : F.decode();
		} catch (F) {
			throw new DataStreamError(`Cannot decode compressed data stream ${c} as text: ${F}`, DataStreamErrorReason.DecodeFailed);
		}
	};
	return new TransformStream({
		transform: (F, z) => {
			let B = R(F);
			B.length > 0 && (z.enqueue(new DataStream_Chunk({
				streamId: c,
				chunkIndex: numberToBigInt(L),
				content: I.encode(B)
			})), L += 1);
		},
		flush: (F) => {
			let z = R();
			z.length > 0 && (F.enqueue(new DataStream_Chunk({
				streamId: c,
				chunkIndex: numberToBigInt(L),
				content: I.encode(z)
			})), L += 1);
		}
	});
}
function inflateRawByteChunkStream(c, F, I) {
	return c.pipeThrough(ensureOrderedChunks(F)).pipeThrough(chunksToBytes()).pipeThrough(inflateRawTransform()).pipeThrough(maxDecompressedLengthGuard(F, I)).pipeThrough(bytesToChunks(F));
}
function inflateRawChunkStream(c, F, I) {
	return c.pipeThrough(ensureOrderedChunks(F)).pipeThrough(chunksToBytes()).pipeThrough(inflateRawTransform()).pipeThrough(maxDecompressedLengthGuard(F, I)).pipeThrough(bytesToDecodedUtf8(F));
}
function maxDecompressedLengthGuard(c, F) {
	let I = 0;
	return new TransformStream({ transform: (L, R) => {
		if (I += L.byteLength, I > F) throw new DataStreamError(`Data stream ${c} exceeds the maximum payload size of ${F} bytes`, DataStreamErrorReason.PayloadTooLarge);
		R.enqueue(L);
	} });
}
var BaseStreamWriter = class {
	constructor(c, F, I) {
		this.writableStream = c, this.defaultWriter = c.getWriter(), this.onClose = I, this.info = F;
	}
	write(c) {
		return this.defaultWriter.write(c);
	}
	close() {
		return __awaiter(this, void 0, void 0, function* () {
			var c;
			yield this.defaultWriter.close(), this.defaultWriter.releaseLock(), (c = this.onClose) == null || c.call(this);
		});
	}
}, TextStreamWriter = class extends BaseStreamWriter {}, ByteStreamWriter = class extends BaseStreamWriter {};
function buildTextStreamHeader(c, F, I) {
	return new DataStream_Header({
		streamId: c.id,
		mimeType: c.mimeType,
		topic: c.topic,
		timestamp: numberToBigInt(c.timestamp),
		totalLength: numberToBigInt(c.size),
		attributes: c.attributes,
		compression: I?.compression ?? DataStream_CompressionType.NONE,
		inlineContent: I?.inlineContent,
		contentHeader: {
			case: "textHeader",
			value: new DataStream_TextHeader({
				version: F?.version,
				attachedStreamIds: c.attachedStreamIds,
				replyToStreamId: F?.replyToStreamId,
				operationType: F?.type === "update" ? DataStream_OperationType.UPDATE : DataStream_OperationType.CREATE
			})
		}
	});
}
function buildByteStreamHeader(c, F) {
	return new DataStream_Header({
		streamId: c.id,
		mimeType: c.mimeType,
		topic: c.topic,
		timestamp: numberToBigInt(c.timestamp),
		totalLength: numberToBigInt(c.size),
		attributes: c.attributes,
		compression: F?.compression ?? DataStream_CompressionType.NONE,
		inlineContent: F?.inlineContent,
		contentHeader: {
			case: "byteHeader",
			value: new DataStream_ByteHeader({ name: c.name })
		}
	});
}
function createStreamHeaderPacket(c, F) {
	return new DataPacket({
		destinationIdentities: F,
		value: {
			case: "streamHeader",
			value: c
		}
	});
}
var textEncoder = new TextEncoder(), OutgoingDataStreamManager = class {
	constructor(c, F, I, L, R) {
		this.engine = c, this.log = F, this.getRemoteParticipantClientProtocol = I, this.getRemoteParticipantCapabilities = L, this.getAllRemoteParticipantIdentities = R;
	}
	setupEngine(c) {
		this.engine = c;
	}
	sendText(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			var I;
			let L = crypto.randomUUID(), R = textEncoder.encode(c), z = R.byteLength, B = F?.compress ?? !0, V = {
				id: L,
				mimeType: "text/plain",
				timestamp: Date.now(),
				topic: F?.topic ?? "",
				size: z,
				attributes: F?.attributes,
				encryptionType: this.engine.e2eeManager?.isDataChannelEncryptionEnabled ? Encryption_Type.GCM : Encryption_Type.NONE
			}, H = B && isDeflateRawCompressionSupported() && this.allRecipientsSupportV2(F?.destinationIdentities) && this.allRecipientsSupportCompression(F?.destinationIdentities) ? MaybeCollectedStream.fromStream(readableFromBytes(R).pipeThrough(deflateRawTransform())) : null;
			if ((!F?.attachments || F.attachments.length === 0) && this.allRecipientsSupportV2(F?.destinationIdentities)) {
				let c = R, L = DataStream_CompressionType.NONE;
				if (H) {
					let F = yield H.collect();
					F.byteLength < R.byteLength && (c = F, L = DataStream_CompressionType.DEFLATE_RAW);
				}
				let z = createStreamHeaderPacket(buildTextStreamHeader(V, void 0, {
					compression: L,
					inlineContent: c
				}), F?.destinationIdentities);
				if (z.toBinary().byteLength <= STREAM_CHUNK_SIZE_BYTES) return yield this.engine.sendDataPacket(z, DataChannelKind.RELIABLE), (I = F?.onProgress) == null || I.call(F, 1), V;
			}
			let U = (F?.attachments)?.map(() => crypto.randomUUID()), W = U ? U.length + 1 : 1, G = Array(W).fill(0), K = (c, I) => {
				var L;
				G[I] = c, (L = F?.onProgress) == null || L.call(F, G.reduce((c, F) => c + F, 0) / W);
			};
			if (H) {
				V.attachedStreamIds = U;
				let c = createStreamHeaderPacket(buildTextStreamHeader(V, void 0, { compression: DataStream_CompressionType.DEFLATE_RAW }), F?.destinationIdentities);
				yield this.sendChunkedByteStream(c, L, F?.destinationIdentities, H.stream().pipeThrough(progressReportingStream(R.length, (c) => K(c, 0)))), R.length === 0 && K(1, 0);
			} else {
				let I = yield this.streamText({
					streamId: L,
					totalSize: z,
					destinationIdentities: F?.destinationIdentities,
					topic: F?.topic,
					attachedStreamIds: U,
					attributes: F?.attributes
				});
				yield I.write(c), K(1, 0), yield I.close(), V = I.info;
			}
			return F?.attachments && U && (yield Promise.all(F.attachments.map((c, I) => __awaiter(this, void 0, void 0, function* () {
				return this._sendFile(U[I], c, {
					topic: F.topic,
					mimeType: c.type,
					destinationIdentities: F.destinationIdentities,
					compress: F.compress,
					onProgress: (c) => {
						K(c, I + 1);
					}
				});
			})))), V;
		});
	}
	sendBytes(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			var I, L;
			let R = crypto.randomUUID(), z = F?.destinationIdentities, B = F?.compress ?? !0, V = {
				id: R,
				name: F?.name ?? "unknown",
				mimeType: F?.mimeType ?? "application/octet-stream",
				timestamp: Date.now(),
				topic: F?.topic ?? "",
				size: c.byteLength,
				attributes: F?.attributes,
				encryptionType: this.engine.e2eeManager?.isDataChannelEncryptionEnabled ? Encryption_Type.GCM : Encryption_Type.NONE
			}, H = progressReportingStream(c.length, F?.onProgress), U = B && isDeflateRawCompressionSupported() && this.allRecipientsSupportV2(z) && this.allRecipientsSupportCompression(z) ? MaybeCollectedStream.fromStream(readableFromBytes(c).pipeThrough(H).pipeThrough(deflateRawTransform())) : null;
			if (this.allRecipientsSupportV2(z)) {
				let L = c, R = DataStream_CompressionType.NONE;
				if (U) {
					let F = yield U.collect();
					F.byteLength < c.byteLength && (L = F, R = DataStream_CompressionType.DEFLATE_RAW);
				}
				let B = createStreamHeaderPacket(buildByteStreamHeader(V, {
					compression: R,
					inlineContent: L
				}), z);
				if (B.toBinary().byteLength <= STREAM_CHUNK_SIZE_BYTES) return yield this.engine.sendDataPacket(B, DataChannelKind.RELIABLE), (I = F?.onProgress) == null || I.call(F, 1), V;
			}
			let W = createStreamHeaderPacket(buildByteStreamHeader(V, { compression: U ? DataStream_CompressionType.DEFLATE_RAW : DataStream_CompressionType.NONE }), z), G = U ? U.stream() : readableFromBytes(c).pipeThrough(H);
			return yield this.sendChunkedByteStream(W, R, z, G), c.length === 0 && ((L = F?.onProgress) == null || L.call(F, 1)), V;
		});
	}
	allRecipientsSupportV2(c) {
		return (c && c.length > 0 ? c : this.getAllRemoteParticipantIdentities()).every((c) => this.getRemoteParticipantClientProtocol(c) >= 2);
	}
	allRecipientsSupportCompression(c) {
		return (c && c.length > 0 ? c : this.getAllRemoteParticipantIdentities()).every((c) => this.getRemoteParticipantCapabilities(c).includes(ClientInfo_Capability.CAP_COMPRESSION_DEFLATE_RAW));
	}
	sendChunkedByteStream(c, F, I, L) {
		return __awaiter(this, void 0, void 0, function* () {
			var R, z, B, V;
			let H = this.engine;
			yield sendHeaderPacket(H, c);
			let U = 0;
			try {
				for (var W = !0, G = __asyncValues(readBytesInChunks(L, STREAM_CHUNK_SIZE_BYTES)), K; K = yield G.next(), R = K.done, !R; W = !0) {
					V = K.value, W = !1;
					let c = new DataPacket({
						destinationIdentities: I,
						value: {
							case: "streamChunk",
							value: new DataStream_Chunk({
								content: V,
								streamId: F,
								chunkIndex: numberToBigInt(U)
							})
						}
					});
					yield H.sendDataPacket(c, DataChannelKind.RELIABLE), U += 1;
				}
			} catch (c) {
				z = { error: c };
			} finally {
				try {
					!W && !R && (B = G.return) && (yield B.call(G));
				} finally {
					if (z) throw z.error;
				}
			}
			yield sendStreamTrailer(F, I, H);
		});
	}
	streamText(c) {
		return __awaiter(this, void 0, void 0, function* () {
			let F = c?.streamId ?? crypto.randomUUID(), I = c?.destinationIdentities, L = {
				id: F,
				mimeType: "text/plain",
				timestamp: Date.now(),
				topic: c?.topic ?? "",
				size: c?.totalSize,
				attributes: c?.attributes,
				encryptionType: this.engine.e2eeManager?.isDataChannelEncryptionEnabled ? Encryption_Type.GCM : Encryption_Type.NONE,
				attachedStreamIds: c?.attachedStreamIds
			}, R = createStreamHeaderPacket(buildTextStreamHeader(L, c), I);
			yield sendHeaderPacket(this.engine, R);
			let z = 0, B = this.engine, V = new WritableStream({
				write(c) {
					return __awaiter(this, void 0, void 0, function* () {
						for (let L of splitUtf8(c, STREAM_CHUNK_SIZE_BYTES)) {
							let c = new DataPacket({
								destinationIdentities: I,
								value: {
									case: "streamChunk",
									value: new DataStream_Chunk({
										content: L,
										streamId: F,
										chunkIndex: numberToBigInt(z)
									})
								}
							});
							yield B.sendDataPacket(c, DataChannelKind.RELIABLE), z += 1;
						}
					});
				},
				close() {
					return __awaiter(this, void 0, void 0, function* () {
						yield sendStreamTrailer(F, I, B);
					});
				},
				abort(c) {
					console.log("Sink error:", c);
				}
			}), H = () => __awaiter(this, void 0, void 0, function* () {
				yield U.close();
			});
			B.once(EngineEvent.Closing, H);
			let U = new TextStreamWriter(V, L, () => this.engine.off(EngineEvent.Closing, H));
			return U;
		});
	}
	sendFile(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			let I = crypto.randomUUID();
			return yield this._sendFile(I, c, F), { id: I };
		});
	}
	_sendFile(c, F, I) {
		return __awaiter(this, void 0, void 0, function* () {
			var L;
			let R = I?.destinationIdentities, z = (I?.compress ?? !0) && isDeflateRawCompressionSupported() && this.allRecipientsSupportV2(R) && this.allRecipientsSupportCompression(R), B = {
				id: c,
				name: F.name,
				mimeType: I?.mimeType ?? F.type,
				topic: I?.topic ?? "",
				timestamp: Date.now(),
				size: F.size,
				encryptionType: this.engine.e2eeManager?.isDataChannelEncryptionEnabled ? Encryption_Type.GCM : Encryption_Type.NONE
			}, V = createStreamHeaderPacket(buildByteStreamHeader(B, { compression: z ? DataStream_CompressionType.DEFLATE_RAW : DataStream_CompressionType.NONE }), R), H = F.stream().pipeThrough(progressReportingStream(F.size, I?.onProgress)), U = z ? H.pipeThrough(deflateRawTransform()) : H;
			return yield this.sendChunkedByteStream(V, c, R, U), F.size === 0 && ((L = I?.onProgress) == null || L.call(I, 1)), B;
		});
	}
	streamBytes(c) {
		return __awaiter(this, void 0, void 0, function* () {
			let F = c?.streamId ?? crypto.randomUUID(), I = c?.destinationIdentities, L = {
				id: F,
				mimeType: c?.mimeType ?? "application/octet-stream",
				topic: c?.topic ?? "",
				timestamp: Date.now(),
				attributes: c?.attributes,
				size: c?.totalSize,
				name: c?.name ?? "unknown",
				encryptionType: this.engine.e2eeManager?.isDataChannelEncryptionEnabled ? Encryption_Type.GCM : Encryption_Type.NONE
			}, z = createStreamHeaderPacket(buildByteStreamHeader(L), I);
			yield sendHeaderPacket(this.engine, z);
			let B = 0, V = new _(), H = this.engine, U = this.log;
			return new ByteStreamWriter(new WritableStream({
				write(c) {
					return __awaiter(this, void 0, void 0, function* () {
						let L = yield V.lock(), R = 0;
						try {
							for (; R < c.byteLength;) {
								let L = c.slice(R, R + STREAM_CHUNK_SIZE_BYTES), z = new DataPacket({
									destinationIdentities: I,
									value: {
										case: "streamChunk",
										value: new DataStream_Chunk({
											content: L,
											streamId: F,
											chunkIndex: numberToBigInt(B)
										})
									}
								});
								yield H.sendDataPacket(z, DataChannelKind.RELIABLE), B += 1, R += L.byteLength;
							}
						} finally {
							L();
						}
					});
				},
				close() {
					return __awaiter(this, void 0, void 0, function* () {
						yield sendStreamTrailer(F, I, H);
					});
				},
				abort(c) {
					U.error("Sink error:", c);
				}
			}), L);
		});
	}
}, MaybeCollectedStream = class c {
	constructor(c) {
		this.state = c;
	}
	static fromStream(F) {
		return new c({
			type: "stream",
			stream: F
		});
	}
	collect() {
		return __awaiter(this, void 0, void 0, function* () {
			switch (this.state.type) {
				case "stream":
					let c = yield collect(this.state.stream);
					return this.state = {
						type: "collected",
						bytes: c
					}, c;
				case "collected": return this.state.bytes;
			}
		});
	}
	stream() {
		switch (this.state.type) {
			case "stream": return this.state.stream;
			case "collected": return readableFromBytes(this.state.bytes);
		}
	}
};
function progressReportingStream(c, F) {
	let I = 0;
	return new TransformStream({ transform(L, R) {
		I += L.byteLength, F && typeof c == "number" && c > 0 && F(Math.min(I / c, 1)), R.enqueue(L);
	} });
}
function sendHeaderPacket(c, F) {
	return __awaiter(this, void 0, void 0, function* () {
		if (F.toBinary().byteLength > STREAM_CHUNK_SIZE_BYTES) throw new DataStreamError(`data stream header exceeds the ${STREAM_CHUNK_SIZE_BYTES}-byte limit; reduce attribute size`, DataStreamErrorReason.HeaderTooLarge);
		yield c.sendDataPacket(F, DataChannelKind.RELIABLE);
	});
}
function sendStreamTrailer(c, F, I) {
	return __awaiter(this, void 0, void 0, function* () {
		let L = new DataPacket({
			destinationIdentities: F,
			value: {
				case: "streamTrailer",
				value: new DataStream_Trailer({ streamId: c })
			}
		});
		yield I.sendDataPacket(L, DataChannelKind.RELIABLE);
	});
}
function abortSignalAny(c) {
	if (c.length === 0) return new AbortController().signal;
	if (c.length === 1) return c[0];
	for (let F of c) if (F.aborted) return F;
	let F = new AbortController(), I = Array(c.length), L = () => {
		for (let c of I) c();
	};
	return c.forEach((c, R) => {
		let z = () => {
			F.abort(c.reason), L();
		};
		c.addEventListener("abort", z), I[R] = () => c.removeEventListener("abort", z);
	}), F.signal;
}
function abortSignalTimeout(c) {
	let F = new AbortController();
	return setTimeout(() => {
		F.abort(new DOMException(`signal timed out after ${c} ms`, "TimeoutError"));
	}, c), F.signal;
}
var U8_LENGTH_BYTES = 1, U16_LENGTH_BYTES = 2, U32_LENGTH_BYTES = 4, U64_LENGTH_BYTES = 8, SUPPORTED_VERSION = 0, BASE_HEADER_LEN = 12, VERSION_SHIFT = 5, VERSION_MASK = 7, FRAME_MARKER_SHIFT = 3, FRAME_MARKER_MASK = 3, FRAME_MARKER_START = 2, FRAME_MARKER_FINAL = 1, FRAME_MARKER_INTER = 0, FRAME_MARKER_SINGLE = 3, EXT_WORDS_INDICATOR_SIZE = 2, EXT_FLAG_SHIFT = 2, EXT_FLAG_MASK = 1, EXT_TAG_PADDING = 0, DataTrackDeserializeErrorReason;
(function(c) {
	c[c.TooShort = 0] = "TooShort", c[c.HeaderOverrun = 1] = "HeaderOverrun", c[c.MissingExtWords = 2] = "MissingExtWords", c[c.UnsupportedVersion = 3] = "UnsupportedVersion", c[c.InvalidHandle = 4] = "InvalidHandle", c[c.MalformedExt = 5] = "MalformedExt";
})(DataTrackDeserializeErrorReason ||= {});
var DataTrackDeserializeError = class c extends LivekitReasonedError {
	constructor(c, F, I) {
		super(19, c, I), this.name = "DataTrackDeserializeError", this.reason = F, this.reasonName = DataTrackDeserializeErrorReason[F];
	}
	static tooShort() {
		return new c("Too short to contain a valid header", DataTrackDeserializeErrorReason.TooShort);
	}
	static headerOverrun() {
		return new c("Header exceeds total packet length", DataTrackDeserializeErrorReason.HeaderOverrun);
	}
	static missingExtWords() {
		return new c("Extension word indicator is missing", DataTrackDeserializeErrorReason.MissingExtWords);
	}
	static unsupportedVersion(F) {
		return new c(`Unsupported version ${F}`, DataTrackDeserializeErrorReason.UnsupportedVersion);
	}
	static invalidHandle(F) {
		return new c(`invalid track handle: ${F.message}`, DataTrackDeserializeErrorReason.InvalidHandle, { cause: F });
	}
	static malformedExt(F) {
		return new c(`Extension with tag ${F} is malformed`, DataTrackDeserializeErrorReason.MalformedExt);
	}
}, DataTrackSerializeErrorReason;
(function(c) {
	c[c.TooSmallForHeader = 0] = "TooSmallForHeader", c[c.TooSmallForPayload = 1] = "TooSmallForPayload";
})(DataTrackSerializeErrorReason ||= {});
var DataTrackSerializeError = class c extends LivekitReasonedError {
	constructor(c, F, I) {
		super(19, c, I), this.name = "DataTrackSerializeError", this.reason = F, this.reasonName = DataTrackSerializeErrorReason[F];
	}
	static tooSmallForHeader() {
		return new c("Buffer cannot fit header", DataTrackSerializeErrorReason.TooSmallForHeader);
	}
	static tooSmallForPayload() {
		return new c("Buffer cannot fit payload", DataTrackSerializeErrorReason.TooSmallForPayload);
	}
}, Serializable = class {
	toBinary() {
		let c = this.toBinaryLengthBytes(), F = new ArrayBuffer(c), I = new DataView(F), L = this.toBinaryInto(I);
		if (c !== L) throw Error(`${this.constructor.name}.toBinary: written bytes (${L} bytes) not equal to allocated array buffer length (${c} bytes).`);
		return new Uint8Array(F);
	}
}, DataTrackExtensionTag;
(function(c) {
	c[c.UserTimestamp = 2] = "UserTimestamp", c[c.E2ee = 1] = "E2ee";
})(DataTrackExtensionTag ||= {});
var DataTrackExtension = class extends Serializable {}, DataTrackUserTimestampExtension = class c extends DataTrackExtension {
	constructor(c) {
		super(), this.timestamp = c;
	}
	toBinaryLengthBytes() {
		return U8_LENGTH_BYTES + U8_LENGTH_BYTES + c.lengthBytes;
	}
	toBinaryInto(F) {
		let I = 0;
		F.setUint8(I, c.tag), I += U8_LENGTH_BYTES, F.setUint8(I, c.lengthBytes), I += U8_LENGTH_BYTES, F.setBigUint64(I, this.timestamp), I += U64_LENGTH_BYTES;
		let L = this.toBinaryLengthBytes();
		if (I !== L) throw Error(`DataTrackUserTimestampExtension.toBinaryInto: Wrote ${I} bytes but expected length was ${L} bytes`);
		return I;
	}
	toJSON() {
		return {
			tag: c.tag,
			lengthBytes: c.lengthBytes,
			timestamp: this.timestamp
		};
	}
};
DataTrackUserTimestampExtension.tag = DataTrackExtensionTag.UserTimestamp, DataTrackUserTimestampExtension.lengthBytes = 8;
var DataTrackE2eeExtension = class c extends DataTrackExtension {
	constructor(c, F) {
		super(), this.keyIndex = c, this.iv = F;
	}
	toBinaryLengthBytes() {
		return U8_LENGTH_BYTES + U8_LENGTH_BYTES + c.lengthBytes;
	}
	toBinaryInto(F) {
		let I = 0;
		F.setUint8(I, c.tag), I += U8_LENGTH_BYTES, F.setUint8(I, c.lengthBytes), I += U8_LENGTH_BYTES, F.setUint8(I, this.keyIndex), I += U8_LENGTH_BYTES;
		for (let c = 0; c < this.iv.length; c += 1) F.setUint8(I, this.iv[c]), I += U8_LENGTH_BYTES;
		let L = this.toBinaryLengthBytes();
		if (I !== L) throw Error(`DataTrackE2eeExtension.toBinaryInto: Wrote ${I} bytes but expected length was ${L} bytes`);
		return I;
	}
	toJSON() {
		return {
			tag: c.tag,
			lengthBytes: c.lengthBytes,
			keyIndex: this.keyIndex,
			iv: this.iv
		};
	}
};
DataTrackE2eeExtension.tag = DataTrackExtensionTag.E2ee, DataTrackE2eeExtension.lengthBytes = 13;
var DataTrackExtensions = class c extends Serializable {
	constructor() {
		let c = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : {};
		super(), this.userTimestamp = c.userTimestamp, this.e2ee = c.e2ee;
	}
	toBinaryLengthBytes() {
		let c = 0;
		return this.userTimestamp && (c += this.userTimestamp.toBinaryLengthBytes()), this.e2ee && (c += this.e2ee.toBinaryLengthBytes()), c;
	}
	toBinaryInto(c) {
		let F = 0;
		if (this.e2ee) {
			let I = this.e2ee.toBinaryInto(c);
			F += I;
		}
		if (this.userTimestamp) {
			let I = this.userTimestamp.toBinaryInto(new DataView(c.buffer, c.byteOffset + F));
			F += I;
		}
		let I = this.toBinaryLengthBytes();
		if (F !== I) throw Error(`DataTrackExtensions.toBinaryInto: Wrote ${F} bytes but expected length was ${I} bytes`);
		return F;
	}
	static fromBinary(F) {
		let I = coerceToDataView(F), L, R, z = 0;
		for (; I.byteLength - z >= U8_LENGTH_BYTES + U8_LENGTH_BYTES;) {
			let c = I.getUint8(z);
			z += U8_LENGTH_BYTES;
			let F = I.getUint8(z);
			if (z += U8_LENGTH_BYTES, c !== EXT_TAG_PADDING) switch (c) {
				case DataTrackExtensionTag.UserTimestamp:
					if (I.byteLength - z < DataTrackUserTimestampExtension.lengthBytes) throw DataTrackDeserializeError.malformedExt(c);
					L = new DataTrackUserTimestampExtension(I.getBigUint64(z)), z += F;
					break;
				case DataTrackExtensionTag.E2ee:
					if (I.byteLength - z < DataTrackE2eeExtension.lengthBytes) throw DataTrackDeserializeError.malformedExt(c);
					let B = I.getUint8(z), V = new Uint8Array(12);
					for (let c = 0; c < V.length; c += 1) {
						let F = z;
						F += U8_LENGTH_BYTES, F += c * U8_LENGTH_BYTES, V[c] = I.getUint8(F);
					}
					R = new DataTrackE2eeExtension(B, V), z += F;
					break;
				default:
					if (I.byteLength - z < F) throw DataTrackDeserializeError.malformedExt(c);
					z += F;
					break;
			}
		}
		return [new c({
			userTimestamp: L,
			e2ee: R
		}), I.byteLength];
	}
	toJSON() {
		return {
			userTimestamp: this.userTimestamp?.toJSON() ?? null,
			e2ee: this.e2ee?.toJSON() ?? null
		};
	}
}, DataTrackFrameInternal = {
	from(c) {
		return {
			payload: c.payload,
			extensions: new DataTrackExtensions({ userTimestamp: c.userTimestamp ? new DataTrackUserTimestampExtension(c.userTimestamp) : void 0 })
		};
	},
	lossyIntoFrame(c) {
		return {
			payload: c.payload,
			userTimestamp: c.extensions.userTimestamp?.timestamp
		};
	}
}, TrackSymbol = Symbol.for("lk.track"), DataTrackSymbol = Symbol.for("lk.data-track"), RemoteDataTrack = class {
	constructor(c, F, I) {
		this.trackSymbol = TrackSymbol, this.isLocal = !1, this.typeSymbol = DataTrackSymbol, this.info = c, this.manager = F, this.publisherIdentity = I.publisherIdentity;
	}
	subscribe(c) {
		try {
			let F = _slicedToArray(this.manager.openSubscriptionStream(this.info.sid, c?.signal, c?.bufferSize), 2), I = F[0];
			return F[1].catch(() => {}), I;
		} catch (c) {
			throw c;
		}
	}
	setPipelineOptions(c) {
		this.manager.setPipelineOptions(this.info.sid, c);
	}
}, DataTrackPacketHeader = class c extends Serializable {
	constructor(c) {
		super(), this.marker = c.marker, this.trackHandle = c.trackHandle, this.sequence = c.sequence, this.frameNumber = c.frameNumber, this.timestamp = c.timestamp, this.extensions = c.extensions ?? new DataTrackExtensions();
	}
	extensionsMetrics() {
		let c = this.extensions.toBinaryLengthBytes(), F = Math.ceil((EXT_WORDS_INDICATOR_SIZE + c) / 4);
		return {
			lengthBytes: c,
			lengthWords: F,
			paddingLengthBytes: F * 4 - EXT_WORDS_INDICATOR_SIZE - c
		};
	}
	toBinaryLengthBytes() {
		let c = this.extensionsMetrics(), F = c.lengthBytes, I = c.paddingLengthBytes, L = BASE_HEADER_LEN;
		return F > 0 && (L += EXT_WORDS_INDICATOR_SIZE + F + I), L;
	}
	toBinaryInto(c) {
		if (c.byteLength < this.toBinaryLengthBytes()) throw DataTrackSerializeError.tooSmallForHeader();
		let F = SUPPORTED_VERSION << VERSION_SHIFT, I;
		switch (this.marker) {
			case FrameMarker.Inter:
				I = FRAME_MARKER_INTER;
				break;
			case FrameMarker.Final:
				I = FRAME_MARKER_FINAL;
				break;
			case FrameMarker.Start:
				I = FRAME_MARKER_START;
				break;
			case FrameMarker.Single:
				I = FRAME_MARKER_SINGLE;
				break;
		}
		F |= I << FRAME_MARKER_SHIFT;
		let L = this.extensionsMetrics(), R = L.lengthBytes, z = L.lengthWords, B = L.paddingLengthBytes;
		R > 0 && (F |= 1 << EXT_FLAG_SHIFT);
		let V = 0;
		if (c.setUint8(V, F), V += U8_LENGTH_BYTES, c.setUint8(V, 0), V += U8_LENGTH_BYTES, c.setUint16(V, this.trackHandle), V += U16_LENGTH_BYTES, c.setUint16(V, this.sequence.value), V += U16_LENGTH_BYTES, c.setUint16(V, this.frameNumber.value), V += U16_LENGTH_BYTES, c.setUint32(V, this.timestamp.asTicks()), V += U32_LENGTH_BYTES, R > 0) {
			let F = z - 1;
			c.setUint16(V, F), V += U16_LENGTH_BYTES;
			let I = this.extensions.toBinaryInto(new DataView(c.buffer, c.byteOffset + V));
			V += I;
			for (let F = 0; F < B; F += 1) c.setUint8(V, 0), V += U8_LENGTH_BYTES;
		}
		let H = this.toBinaryLengthBytes();
		if (V !== H) throw Error(`DataTrackPacketHeader.toBinaryInto: Wrote ${V} bytes but expected length was ${H} bytes`);
		return H;
	}
	static fromBinary(F) {
		let I = coerceToDataView(F);
		if (I.byteLength < BASE_HEADER_LEN) throw DataTrackDeserializeError.tooShort();
		let L = 0, R = I.getUint8(L);
		L += U8_LENGTH_BYTES;
		let z = R >> VERSION_SHIFT & VERSION_MASK;
		if (z > SUPPORTED_VERSION) throw DataTrackDeserializeError.unsupportedVersion(z);
		let B;
		switch (R >> FRAME_MARKER_SHIFT & FRAME_MARKER_MASK) {
			case FRAME_MARKER_START:
				B = FrameMarker.Start;
				break;
			case FRAME_MARKER_FINAL:
				B = FrameMarker.Final;
				break;
			case FRAME_MARKER_SINGLE:
				B = FrameMarker.Single;
				break;
			case FRAME_MARKER_INTER:
			default:
				B = FrameMarker.Inter;
				break;
		}
		let V = (R >> EXT_FLAG_SHIFT & EXT_FLAG_MASK) > 0;
		L += U8_LENGTH_BYTES;
		let H;
		try {
			H = DataTrackHandle.fromNumber(I.getUint16(L));
		} catch (c) {
			throw c instanceof DataTrackHandleError && (c.isReason(DataTrackHandleErrorReason.Reserved) || c.isReason(DataTrackHandleErrorReason.TooLarge)) ? DataTrackDeserializeError.invalidHandle(c) : c;
		}
		L += U16_LENGTH_BYTES;
		let U = WrapAroundUnsignedInt.u16(I.getUint16(L));
		L += U16_LENGTH_BYTES;
		let W = WrapAroundUnsignedInt.u16(I.getUint16(L));
		L += U16_LENGTH_BYTES;
		let G = DataTrackTimestamp.fromRtpTicks(I.getUint32(L));
		L += U32_LENGTH_BYTES;
		let K = new DataTrackExtensions();
		if (V) {
			if (I.byteLength - L < U16_LENGTH_BYTES) throw DataTrackDeserializeError.missingExtWords();
			let c = I.getUint16(L);
			L += U16_LENGTH_BYTES;
			let F = 4 * (c + 1) - EXT_WORDS_INDICATOR_SIZE;
			if (L + F > I.byteLength) throw DataTrackDeserializeError.headerOverrun();
			let R = new DataView(I.buffer, I.byteOffset + L, F), z = _slicedToArray(DataTrackExtensions.fromBinary(R), 2), B = z[0], V = z[1];
			K = B, L += V;
		}
		return [new c({
			marker: B,
			trackHandle: H,
			sequence: U,
			frameNumber: W,
			timestamp: G,
			extensions: K
		}), L];
	}
	toJSON() {
		return {
			marker: this.marker,
			trackHandle: this.trackHandle,
			sequence: this.sequence.value,
			frameNumber: this.frameNumber.value,
			timestamp: this.timestamp.asTicks(),
			extensions: this.extensions.toJSON()
		};
	}
}, FrameMarker;
(function(c) {
	c[c.Start = 0] = "Start", c[c.Inter = 1] = "Inter", c[c.Final = 2] = "Final", c[c.Single = 3] = "Single";
})(FrameMarker ||= {});
var DataTrackPacket = class c extends Serializable {
	constructor(c, F) {
		super(), this.header = c, this.payload = F;
	}
	toBinaryLengthBytes() {
		return this.header.toBinaryLengthBytes() + this.payload.byteLength;
	}
	toBinaryInto(c) {
		let F = 0, I = this.header.toBinaryInto(c);
		if (F += I, c.byteLength - F < this.payload.byteLength) throw DataTrackSerializeError.tooSmallForPayload();
		for (let I = 0; I < this.payload.length; I += 1) c.setUint8(F, this.payload[I]), F += U8_LENGTH_BYTES;
		let L = this.toBinaryLengthBytes();
		if (F !== L) throw Error(`DataTrackPacket.toBinaryInto: Wrote ${F} bytes but expected length was ${L} bytes`);
		return L;
	}
	static fromBinary(F) {
		let I = coerceToDataView(F), L = _slicedToArray(DataTrackPacketHeader.fromBinary(I), 2), R = L[0], z = L[1], B = I.buffer.slice(I.byteOffset + z, I.byteOffset + I.byteLength);
		return [new c(R, new Uint8Array(B)), I.byteLength];
	}
	toJSON() {
		return {
			header: this.header.toJSON(),
			payload: this.payload
		};
	}
}, log$3 = getLogger(LoggerNames.DataTracks), DataTrackDepacketizerDropError = class c extends LivekitReasonedError {
	constructor(c, F, I, L) {
		super(19, `Frame ${I} dropped: ${c}`, L), this.name = "DataTrackDepacketizerDropError", this.reason = F, this.reasonName = DataTrackDepacketizerDropReason[F], this.frameNumber = I;
	}
	static interrupted(F, I) {
		return new c(`Interrupted by the start of a new frame ${I}`, DataTrackDepacketizerDropReason.Interrupted, F);
	}
	static unknownFrame(F) {
		return new c("Initial packet was never received.", DataTrackDepacketizerDropReason.UnknownFrame, F);
	}
	static bufferFull(F) {
		return new c("Reorder buffer is full.", DataTrackDepacketizerDropReason.BufferFull, F);
	}
	static incomplete(F, I, L) {
		return new c(`Not all packets received before final packet. Received ${I} packets, expected ${L} packets.`, DataTrackDepacketizerDropReason.Incomplete, F);
	}
}, DataTrackDepacketizerDropReason;
(function(c) {
	c[c.Interrupted = 0] = "Interrupted", c[c.UnknownFrame = 1] = "UnknownFrame", c[c.BufferFull = 2] = "BufferFull", c[c.Incomplete = 3] = "Incomplete";
})(DataTrackDepacketizerDropReason ||= {});
var DataTrackDepacketizer = class c {
	constructor() {
		this.partials = /* @__PURE__ */ new Map();
	}
	push(c, F) {
		switch (c.header.marker) {
			case FrameMarker.Single: return this.frameFromSingle(c, F);
			case FrameMarker.Start: return this.beginPartial(c, F);
			case FrameMarker.Inter:
			case FrameMarker.Final: return this.pushToPartial(c);
		}
	}
	reset() {
		this.partials.clear();
	}
	peekOldestPartialFrameNumber() {
		let c = this.partials.keys().next();
		return c.done ? null : c.value;
	}
	frameFromSingle(c, F) {
		if (c.header.marker !== FrameMarker.Single) throw Error(`Depacketizer.frameFromSingle: packet.header.marker was not FrameMarker.Single, found ${c.header.marker}.`);
		let I = F?.maxPartialFrames ?? 1;
		if (this.partials.size >= I) {
			let I = this.peekOldestPartialFrameNumber();
			if (typeof I != "number") throw Error(`Depacketizer.frameFromSingle: no oldest frame number found, but partials.size is ${this.partials.size}.`);
			if (this.partials.delete(I), F?.throwOnInterruption) throw DataTrackDepacketizerDropError.interrupted(I, c.header.frameNumber.value);
			log$3.warn(`Data track frame ${I} was interrupted by single-packet frame ${c.header.frameNumber.value}, dropping.`);
		}
		return {
			payload: c.payload,
			extensions: c.header.extensions
		};
	}
	beginPartial(c, F) {
		if (c.header.marker !== FrameMarker.Start) throw Error(`Depacketizer.beginPartial: packet.header.marker was not FrameMarker.Start, found ${c.header.marker}.`);
		let I = c.header.sequence, L = c.header.frameNumber.value, R = {
			startSequence: I,
			extensions: c.header.extensions,
			payloads: new Map([[I.value, c.payload]])
		}, z = F?.maxPartialFrames ?? 1;
		for (; this.partials.size >= z;) {
			let c = this.peekOldestPartialFrameNumber();
			if (typeof c != "number") break;
			if (this.partials.delete(c), F?.throwOnInterruption) throw DataTrackDepacketizerDropError.interrupted(c, L);
			log$3.warn(`Data track partials full (max ${z}), evicted oldest frame ${c} to make room for new frame ${L}.`);
		}
		return this.partials.set(L, R), null;
	}
	pushToPartial(F) {
		if (F.header.marker !== FrameMarker.Inter && F.header.marker !== FrameMarker.Final) throw Error(`Depacketizer.pushToPartial: packet.header.marker was not FrameMarker.Inter or FrameMarker.Final, found ${F.header.marker}.`);
		let I = F.header.frameNumber.value, L = this.partials.get(I);
		if (!L) throw this.partials.delete(I), DataTrackDepacketizerDropError.unknownFrame(I);
		if (L.payloads.size >= c.MAX_BUFFER_PACKETS) throw this.partials.delete(I), DataTrackDepacketizerDropError.bufferFull(I);
		return L.payloads.has(F.header.sequence.value) && log$3.warn(`Data track frame ${I} received duplicate packet for sequence ${F.header.sequence.value}, so replacing with newly received packet.`), L.payloads.set(F.header.sequence.value, F.payload), F.header.marker === FrameMarker.Final ? this.finalize(I, L, F.header.sequence.value) : null;
	}
	finalize(c, F, I) {
		let L = F.payloads.size, R = 0;
		for (let c of F.payloads.values()) R += c.length;
		let z = new Uint8Array(R), B = F.startSequence.clone(), V = 0;
		for (;;) {
			let L = F.payloads.get(B.value);
			if (!L) break;
			F.payloads.delete(B.value);
			let R = z.length - V;
			if (L.length > R) throw Error(`Depacketizer.finalize: Expected at least ${L.length} more bytes left in the payload buffer, only got ${R} bytes.`);
			if (z.set(L, V), V += L.length, B.value != I) {
				B.increment();
				continue;
			}
			return this.partials.delete(c), {
				payload: z,
				extensions: F.extensions
			};
		}
		throw this.partials.delete(c), DataTrackDepacketizerDropError.incomplete(c, L, I - F.startSequence.value + 1);
	}
};
DataTrackDepacketizer.MAX_BUFFER_PACKETS = 128;
var DataTrackSubscribeErrorReason;
(function(c) {
	c[c.Unpublished = 0] = "Unpublished", c[c.Timeout = 1] = "Timeout", c[c.Disconnected = 2] = "Disconnected", c[c.Cancelled = 4] = "Cancelled";
})(DataTrackSubscribeErrorReason ||= {});
var DataTrackSubscribeError = class c extends LivekitReasonedError {
	constructor(c, F, I) {
		super(22, c, I), this.name = "DataTrackSubscribeError", this.reason = F, this.reasonName = DataTrackSubscribeErrorReason[F];
	}
	static unpublished() {
		return new c("The track has been unpublished and is no longer available", DataTrackSubscribeErrorReason.Unpublished);
	}
	static timeout() {
		return new c("Request to subscribe to data track timed-out", DataTrackSubscribeErrorReason.Timeout);
	}
	static disconnected() {
		return new c("Cannot subscribe to data track when disconnected", DataTrackSubscribeErrorReason.Disconnected);
	}
	static cancelled() {
		return new c("Subscription to data track cancelled by caller", DataTrackSubscribeErrorReason.Cancelled);
	}
}, log$2 = getLogger(LoggerNames.DataTracks), IncomingDataTrackPipeline = class {
	constructor(c) {
		let F = c.e2eeManager !== null;
		if (c.info.usesE2ee !== F) throw Error("IncomingDataTrackPipeline: DataTrackInfo.usesE2ee must match presence of decryptionProvider");
		let I = new DataTrackDepacketizer();
		this.publisherIdentity = c.publisherIdentity, this.e2eeManager = c.e2eeManager ?? null, this.depacketizer = I, this.options = c.pipelineOptions ?? {};
	}
	updateE2eeManager(c) {
		this.e2eeManager = c;
	}
	setOptions(c) {
		this.options = c;
	}
	processPacket(c) {
		return __awaiter(this, void 0, void 0, function* () {
			let F = this.depacketize(c);
			return F && (yield this.decryptIfNeeded(F)) || null;
		});
	}
	depacketize(c) {
		let F;
		try {
			F = this.depacketizer.push(c, {
				throwOnInterruption: !1,
				maxPartialFrames: this.options.maxPartialFrames
			});
		} catch (c) {
			return log$2.warn(`Data frame depacketize error: ${c}`), null;
		}
		return F;
	}
	decryptIfNeeded(c) {
		return __awaiter(this, void 0, void 0, function* () {
			let F = this.e2eeManager;
			if (!F) return c;
			let I = c.extensions?.e2ee ?? null;
			if (!I) return log$2.error("Missing E2EE meta"), null;
			let L;
			try {
				L = yield F.handleEncryptedData(c.payload, I.iv, this.publisherIdentity, I.keyIndex);
			} catch (c) {
				return log$2.error(`Error decrypting packet: ${c}`), null;
			}
			return c.payload = L.payload, c;
		});
	}
}, log$1 = getLogger(LoggerNames.DataTracks), SUBSCRIBE_TIMEOUT_MILLISECONDS = 1e4, READABLE_STREAM_DEFAULT_BUFFER_SIZE = 16, IncomingDataTrackManager = class extends eventsExports.EventEmitter {
	constructor(c) {
		super(), this.descriptors = /* @__PURE__ */ new Map(), this.subscriptionHandles = /* @__PURE__ */ new Map(), this.e2eeManager = c?.e2eeManager ?? null;
	}
	updateE2eeManager(c) {
		this.e2eeManager = c;
		for (let F of this.descriptors.values()) F.subscription.type === "active" && F.subscription.pipeline.updateE2eeManager(c);
	}
	setPipelineOptions(c, F) {
		let I = this.descriptors.get(c);
		if (!I) {
			log$1.warn(`Unknown track ${c}, cannot set pipeline options.`);
			return;
		}
		I.pipelineOptions = F, I.subscription.type === "active" && I.subscription.pipeline.setOptions(F);
	}
	openSubscriptionStream(c, F) {
		let I = arguments.length > 2 && arguments[2] !== void 0 ? arguments[2] : READABLE_STREAM_DEFAULT_BUFFER_SIZE, L = null, R = new Future(), z = this.descriptors.get(c), B = () => {
			F?.removeEventListener("abort", H);
		}, V = () => {
			if (B(), !L) {
				log$1.warn(`ReadableStream subscribed to ${c} was not started.`);
				return;
			}
			if (!z || this.descriptors.get(z.info.sid) !== z) {
				log$1.warn(`Unknown track ${c}, skipping cancel...`);
				return;
			}
			if (z.subscription.type !== "active") {
				log$1.warn(`Subscription for track ${c} is not active, skipping cancel...`);
				return;
			}
			z.subscription.streamControllers.delete(L), z.subscription.streamControllers.size === 0 && this.unSubscribeRequest(z.info.sid);
		}, H = () => {
			var c;
			L && (z?.subscription.type === "active" && z.subscription.streamControllers.delete(L), L.error(DataTrackSubscribeError.cancelled()), (c = R.reject) == null || c.call(R, DataTrackSubscribeError.cancelled()), V());
		};
		return [new ReadableStream({
			start: (I) => {
				L = I, this.subscribeRequest(c, F).then(() => __awaiter(this, void 0, void 0, function* () {
					var L, V, U;
					if (!z || this.descriptors.get(z.info.sid) !== z) {
						log$1.error(`Unknown track ${c}`);
						let F = DataTrackSubscribeError.disconnected();
						I.error(F), (L = R.reject) == null || L.call(R, F);
						return;
					}
					if (z.subscription.type !== "active") {
						log$1.error(`Subscription for track ${c} is not active`);
						let F = DataTrackSubscribeError.disconnected();
						I.error(F), (V = R.reject) == null || V.call(R, F);
						return;
					}
					if (F?.aborted) {
						H();
						return;
					}
					F?.addEventListener("abort", H), z.subscription.streamControllers.set(I, B), (U = R.resolve) == null || U.call(R);
				})).catch((c) => {
					var F;
					I.error(c), (F = R.reject) == null || F.call(R, c);
				});
			},
			cancel: () => {
				V();
			}
		}, new CountQueuingStrategy({ highWaterMark: I })), R.promise];
	}
	subscribeRequest(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			let I = this.descriptors.get(c);
			if (!I) throw Error("Cannot subscribe to unknown track");
			let L = (F, I, L) => __awaiter(this, void 0, void 0, function* () {
				if (F.subscription.type === "active") return;
				if (F.subscription.type !== "pending") throw Error(`Descriptor for track ${c} is not pending, found ${F.subscription.type}`);
				let R = abortSignalAny([I, L].filter((c) => c !== void 0)), z = new Future();
				F.subscription.completionFuture.promise.then(() => z.resolve?.call(z)).catch((c) => z.reject?.call(z, c));
				let B = () => {
					var c;
					if (F.subscription.type === "pending") {
						if (--F.subscription.pendingRequestCount, L?.aborted) {
							F.subscription.cancel();
							return;
						}
						if (F.subscription.pendingRequestCount <= 0) {
							F.subscription.cancel();
							return;
						}
						(c = z.reject) == null || c.call(z, DataTrackSubscribeError.cancelled());
					}
				};
				R.aborted && B(), R.addEventListener("abort", B), yield z.promise, R.removeEventListener("abort", B);
			});
			switch (I.subscription.type) {
				case "none": {
					I.subscription = {
						type: "pending",
						completionFuture: new Future(),
						pendingRequestCount: 1,
						cancel: () => {
							var c, F;
							let L = I.subscription;
							I.subscription = { type: "none" }, this.emit("sfuUpdateSubscription", {
								sid: I.info.sid,
								subscribe: !1
							}), L.type === "pending" && ((F = (c = L.completionFuture).reject) == null || F.call(c, R.aborted ? DataTrackSubscribeError.timeout() : DataTrackSubscribeError.cancelled()));
						}
					}, this.emit("sfuUpdateSubscription", {
						sid: c,
						subscribe: !0
					});
					let R = abortSignalTimeout(SUBSCRIBE_TIMEOUT_MILLISECONDS);
					yield L(I, F, R);
					return;
				}
				case "pending":
					I.subscription.pendingRequestCount += 1, yield L(I, F);
					return;
				case "active": return;
			}
		});
	}
	querySubscribed() {
		return __awaiter(this, void 0, void 0, function* () {
			return Array.from(this.descriptors.values()).filter((c) => c.subscription.type === "active").map((c) => [c.info, c.publisherIdentity]);
		});
	}
	unSubscribeRequest(c) {
		let F = this.descriptors.get(c);
		if (!F) throw Error("Cannot subscribe to unknown track");
		if (F.subscription.type !== "active") {
			log$1.warn(`Unexpected descriptor state in unSubscribeRequest, expected active, found ${F.subscription?.type}`);
			return;
		}
		this.closeStreamControllers(F.subscription.streamControllers, c);
		let I = F.subscription;
		F.subscription = { type: "none" }, this.subscriptionHandles.delete(I.subcriptionHandle), this.emit("sfuUpdateSubscription", {
			sid: c,
			subscribe: !1
		});
	}
	closeStreamControllers(c, F) {
		for (let L of c) {
			var I = _slicedToArray(L, 2);
			let c = I[0], R = I[1];
			R();
			try {
				c.close();
			} catch (c) {
				log$1.warn(`Failed to close readable stream for track ${F}: ${c}`);
			}
		}
	}
	receiveSfuPublicationUpdates(c) {
		return __awaiter(this, void 0, void 0, function* () {
			if (c.size === 0) return;
			let F = /* @__PURE__ */ new Map();
			for (let L of c.entries()) {
				var I = _slicedToArray(L, 2);
				let c = I[0], R = I[1], z = /* @__PURE__ */ new Set();
				for (let F of R) z.add(F.sid), !this.descriptors.has(F.sid) && (this.handleSidReassigned(c, F) || (yield this.handleTrackPublished(c, F)));
				F.set(c, z);
			}
			for (let c of F.entries()) {
				var L = _slicedToArray(c, 2);
				let F = L[0], I = L[1], R = Array.from(this.descriptors.entries()).filter((c) => {
					let I = _slicedToArray(c, 2);
					return I[0], I[1].publisherIdentity === F;
				}).map((c) => _slicedToArray(c, 1)[0]).filter((c) => !I.has(c));
				for (let c of R) this.handleTrackUnpublished(c);
			}
		});
	}
	queryPublications() {
		return __awaiter(this, void 0, void 0, function* () {
			return Array.from(this.descriptors.values()).map((c) => c.info);
		});
	}
	handleTrackPublished(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			if (this.descriptors.has(F.sid)) {
				log$1.error(`Existing descriptor for track ${F.sid}`);
				return;
			}
			let I = {
				info: F,
				publisherIdentity: c,
				subscription: { type: "none" },
				pipelineOptions: {}
			};
			this.descriptors.set(I.info.sid, I);
			let L = new RemoteDataTrack(I.info, this, { publisherIdentity: c });
			this.emit("trackPublished", { track: L });
		});
	}
	handleSidReassigned(c, F) {
		let I = Array.from(this.descriptors.entries()).find((I) => {
			let L = _slicedToArray(I, 2);
			L[0];
			let R = L[1];
			return R.publisherIdentity === c && R.info.pubHandle === F.pubHandle;
		});
		if (!I) return !1;
		let L = _slicedToArray(I, 2), R = L[0], z = L[1], B = z.info, V = B.name, H = B.usesE2ee;
		if (V !== F.name || H !== F.usesE2ee) return log$1.warn(`Info mismatch for ${R}, treating as new publication`), !1;
		let U = F.sid;
		if (log$1.debug(`SID reassigned: ${R} -> ${U}`), !this.descriptors.delete(R)) return !1;
		switch (z.info.sid = U, z.subscription.type) {
			case "none": break;
			case "pending":
			case "active":
				this.emit("sfuUpdateSubscription", {
					sid: U,
					subscribe: !0
				});
				break;
		}
		return z.subscription.type === "active" && this.subscriptionHandles.set(z.subscription.subcriptionHandle, U), this.descriptors.set(U, z), !0;
	}
	handleTrackUnpublished(c) {
		let F = this.descriptors.get(c);
		if (!F) {
			log$1.error(`Unknown track ${c}`);
			return;
		}
		this.descriptors.delete(c), F.subscription.type === "active" && (this.closeStreamControllers(F.subscription.streamControllers, c), this.subscriptionHandles.delete(F.subscription.subcriptionHandle)), this.emit("trackUnpublished", {
			sid: c,
			publisherIdentity: F.publisherIdentity
		});
	}
	receivedSfuSubscriberHandles(c) {
		for (let I of c.entries()) {
			var F = _slicedToArray(I, 2);
			let c = F[0], L = F[1];
			this.registerSubscriberHandle(c, L);
		}
	}
	registerSubscriberHandle(c, F) {
		var I, L;
		let R = this.descriptors.get(F);
		if (!R) {
			log$1.error(`Unknown track ${F}`);
			return;
		}
		switch (R.subscription.type) {
			case "none":
				log$1.warn(`No subscription for ${F}`);
				return;
			case "active":
				this.subscriptionHandles.delete(R.subscription.subcriptionHandle), R.subscription.subcriptionHandle = c, this.subscriptionHandles.set(c, F);
				return;
			case "pending": {
				log$1.debug("data track subscription activated", {
					sid: F,
					handle: c
				});
				let z = new IncomingDataTrackPipeline({
					info: R.info,
					publisherIdentity: R.publisherIdentity,
					e2eeManager: this.e2eeManager,
					pipelineOptions: R.pipelineOptions
				}), B = R.subscription;
				R.subscription = {
					type: "active",
					subcriptionHandle: c,
					pipeline: z,
					streamControllers: /* @__PURE__ */ new Map()
				}, this.subscriptionHandles.set(c, F), (L = (I = B.completionFuture).resolve) == null || L.call(I);
			}
		}
	}
	packetReceived(c) {
		return __awaiter(this, void 0, void 0, function* () {
			let F;
			try {
				F = _slicedToArray(DataTrackPacket.fromBinary(c), 1)[0];
			} catch (c) {
				log$1.error(`Failed to deserialize packet: ${c}`);
				return;
			}
			let I = this.subscriptionHandles.get(F.header.trackHandle);
			if (!I) {
				log$1.warn(`Unknown subscriber handle ${F.header.trackHandle}`);
				return;
			}
			let L = this.descriptors.get(I);
			if (!L) {
				log$1.error(`Missing descriptor for track ${I}`);
				return;
			}
			if (L.subscription.type !== "active") {
				log$1.warn(`Received packet for track ${I} without active subscription`);
				return;
			}
			let R = yield L.subscription.pipeline.processPacket(F);
			if (R) for (let c of L.subscription.streamControllers.keys()) {
				if (c.desiredSize !== null && c.desiredSize <= 0) {
					log$1.warn(`Cannot send frame to subscribers: readable stream is full (desiredSize is ${c.desiredSize}). To increase this threshold, set a higher 'options.highWaterMark' when calling .subscribe().`);
					continue;
				}
				let F = DataTrackFrameInternal.lossyIntoFrame(R);
				c.enqueue(F);
			}
		});
	}
	resendSubscriptionUpdates() {
		for (let F of this.descriptors) {
			var c = _slicedToArray(F, 2);
			let I = c[0];
			c[1].subscription.type !== "none" && this.emit("sfuUpdateSubscription", {
				sid: I,
				subscribe: !0
			});
		}
	}
	handleRemoteParticipantDisconnected(c) {
		var F, I;
		for (let L of this.descriptors.values()) if (L.publisherIdentity === c) switch (L.subscription.type) {
			case "none": break;
			case "pending":
				(I = (F = L.subscription.completionFuture).reject) == null || I.call(F, DataTrackSubscribeError.disconnected());
				break;
			case "active":
				this.unSubscribeRequest(L.info.sid);
				break;
		}
	}
	reset() {
		var c, F;
		for (let I of this.descriptors.values()) this.emit("trackUnpublished", {
			sid: I.info.sid,
			publisherIdentity: I.publisherIdentity
		}), I.subscription.type === "pending" && ((F = (c = I.subscription.completionFuture).reject) == null || F.call(c, DataTrackSubscribeError.disconnected())), I.subscription.type === "active" && this.closeStreamControllers(I.subscription.streamControllers, I.info.sid);
		this.descriptors.clear(), this.subscriptionHandles.clear();
	}
}, DataTrackPacketizerError = class c extends LivekitReasonedError {
	constructor(c, F, I) {
		super(19, c, I), this.name = "DataTrackPacketizerError", this.reason = F, this.reasonName = DataTrackPacketizerReason[F];
	}
	static mtuTooShort() {
		return new c("MTU is too short to send frame", DataTrackPacketizerReason.MtuTooShort);
	}
}, DataTrackPacketizerReason;
(function(c) {
	c[c.MtuTooShort = 0] = "MtuTooShort";
})(DataTrackPacketizerReason ||= {});
var DataTrackPacketizer = class c {
	constructor(c, F) {
		this.sequence = WrapAroundUnsignedInt.u16(0), this.frameNumber = WrapAroundUnsignedInt.u16(0), this.clock = DataTrackClock.rtpStartingNow(DataTrackTimestamp.rtpRandom()), this.handle = c, this.mtuSizeBytes = F;
	}
	static computeFrameMarker(c, F) {
		return F <= 1 ? FrameMarker.Single : c === 0 ? FrameMarker.Start : c === F - 1 ? FrameMarker.Final : FrameMarker.Inter;
	}
	*packetize(F, I) {
		let L = this.frameNumber.getThenIncrement(), R = {
			marker: FrameMarker.Inter,
			trackHandle: this.handle,
			sequence: WrapAroundUnsignedInt.u16(0),
			frameNumber: L,
			timestamp: I?.now ?? this.clock.now(),
			extensions: F.extensions
		}, z = new DataTrackPacketHeader(R).toBinaryLengthBytes();
		if (z >= this.mtuSizeBytes) throw DataTrackPacketizerError.mtuTooShort();
		let B = this.mtuSizeBytes - z, V = Math.ceil(F.payload.byteLength / B);
		for (let I = 0, L = 0; L < F.payload.byteLength; H = [I + 1, L + B], I = H[0], L = H[1]) {
			var H;
			let z = this.sequence.getThenIncrement(), U = new DataTrackPacketHeader(Object.assign(Object.assign({}, R), {
				marker: c.computeFrameMarker(I, V),
				sequence: z
			})), W = Math.min(B, F.payload.byteLength - L);
			yield new DataTrackPacket(U, new Uint8Array(F.payload.buffer, F.payload.byteOffset + L, W));
		}
	}
}, DataTrackPublishErrorReason;
(function(c) {
	c[c.NotAllowed = 0] = "NotAllowed", c[c.DuplicateName = 1] = "DuplicateName", c[c.Timeout = 2] = "Timeout", c[c.LimitReached = 3] = "LimitReached", c[c.Disconnected = 4] = "Disconnected", c[c.Cancelled = 5] = "Cancelled", c[c.InvalidName = 6] = "InvalidName", c[c.Unknown = 7] = "Unknown";
})(DataTrackPublishErrorReason ||= {});
var DataTrackPublishError = class c extends LivekitReasonedError {
	constructor(c, F, I) {
		super(21, c, I), this.name = "DataTrackPublishError", this.reason = F, this.reasonName = DataTrackPublishErrorReason[F], this.rawMessage = I?.rawMessage;
	}
	static notAllowed(F) {
		return new c("Data track publishing unauthorized", DataTrackPublishErrorReason.NotAllowed, { rawMessage: F });
	}
	static duplicateName(F) {
		return new c("Track name already taken", DataTrackPublishErrorReason.DuplicateName, { rawMessage: F });
	}
	static invalidName(F) {
		return new c("Track name is invalid", DataTrackPublishErrorReason.InvalidName, { rawMessage: F });
	}
	static timeout() {
		return new c("Publish data track timed-out. Does the LiveKit server support data tracks?", DataTrackPublishErrorReason.Timeout);
	}
	static limitReached(F) {
		return new c("Data track publication limit reached", DataTrackPublishErrorReason.LimitReached, { rawMessage: F });
	}
	static unknown(F, I) {
		return new c(`Received RequestResponse for publishDataTrack, but reason was unrecognised (${F}, ${I})`, DataTrackPublishErrorReason.Unknown);
	}
	static disconnected() {
		return new c("Room disconnected", DataTrackPublishErrorReason.Disconnected);
	}
	static cancelled() {
		return new c("Publish data track cancelled by caller", DataTrackPublishErrorReason.Cancelled);
	}
}, DataTrackPushFrameErrorReason;
(function(c) {
	c[c.TrackUnpublished = 0] = "TrackUnpublished", c[c.Dropped = 1] = "Dropped";
})(DataTrackPushFrameErrorReason ||= {});
var DataTrackPushFrameError = class c extends LivekitReasonedError {
	constructor(c, F, I) {
		super(22, c, I), this.name = "DataTrackPushFrameError", this.reason = F, this.reasonName = DataTrackPushFrameErrorReason[F];
	}
	static trackUnpublished() {
		return new c("Track is no longer published", DataTrackPushFrameErrorReason.TrackUnpublished);
	}
	static dropped(F) {
		return new c("Frame was dropped", DataTrackPushFrameErrorReason.Dropped, { cause: F });
	}
}, DataTrackOutgoingPipelineErrorReason;
(function(c) {
	c[c.Packetizer = 0] = "Packetizer", c[c.Encryption = 1] = "Encryption";
})(DataTrackOutgoingPipelineErrorReason ||= {});
var DataTrackOutgoingPipelineError = class c extends LivekitReasonedError {
	constructor(c, F, I) {
		super(21, c, I), this.name = "DataTrackOutgoingPipelineError", this.reason = F, this.reasonName = DataTrackOutgoingPipelineErrorReason[F];
	}
	static packetizer(F) {
		return new c("Error packetizing frame", DataTrackOutgoingPipelineErrorReason.Packetizer, { cause: F });
	}
	static encryption(F) {
		return new c("Error encrypting frame", DataTrackOutgoingPipelineErrorReason.Encryption, { cause: F });
	}
}, LocalDataTrack = class c {
	constructor(c, F) {
		this.trackSymbol = TrackSymbol, this.isLocal = !0, this.typeSymbol = DataTrackSymbol, this.handle = null, this.log = livekitLogger, this.flushedFuture = new Future(), this.isFlushed = !0, this.handleManagerReset = () => {
			var c, F;
			(F = (c = this.flushedFuture).resolve) == null || F.call(c), this.manager.off("packetsFlushedChange", this.handleManagerPacketsFlushedChange), this.manager.off("reset", this.handleManagerReset);
		}, this.handleManagerPacketsFlushedChange = (c) => {
			var F, I;
			this.isFlushed = c.isFlushed, c.isFlushed && ((I = (F = this.flushedFuture).resolve) == null || I.call(F), this.flushedFuture = new Future());
		}, this.options = c, this.manager = F, this.log = getLogger(LoggerNames.DataTracks), this.manager.on("packetsFlushedChange", this.handleManagerPacketsFlushedChange), this.manager.on("reset", this.handleManagerReset);
	}
	static withExplicitHandle(F, I, L) {
		let R = new c(F, I);
		return R.handle = L, R;
	}
	get info() {
		let c = this.descriptor;
		if (c?.type === "active") return c.info;
	}
	get descriptor() {
		return this.handle ? this.manager.getDescriptor(this.handle) : null;
	}
	publish(c) {
		return __awaiter(this, void 0, void 0, function* () {
			try {
				this.handle = yield this.manager.publishRequest(this.options, c);
			} catch (c) {
				throw c;
			}
		});
	}
	isPublished() {
		return this.descriptor?.type === "active" && this.descriptor.publishState !== "unpublished";
	}
	tryPush(c) {
		if (!this.handle) throw DataTrackPushFrameError.trackUnpublished();
		let F = DataTrackFrameInternal.from(c);
		try {
			return this.manager.tryProcessAndSend(this.handle, F);
		} catch (c) {
			throw c;
		}
	}
	flush() {
		return __awaiter(this, void 0, void 0, function* () {
			if (!this.isFlushed) return this.flushedFuture.promise;
		});
	}
	unpublish() {
		return __awaiter(this, void 0, void 0, function* () {
			if (!this.handle) {
				livekitLogger.warn(`Data track "${this.options.name}" is not published, so unpublishing has no effect.`);
				return;
			}
			try {
				yield this.manager.unpublishRequest(this.handle);
			} catch (c) {
				throw c;
			}
		});
	}
}, DataTrackOutgoingPipeline = class c {
	constructor(F) {
		this.e2eeManager = F.e2eeManager, this.packetizer = new DataTrackPacketizer(F.info.pubHandle, c.TRANSPORT_MTU_BYTES);
	}
	updateE2eeManager(c) {
		this.e2eeManager = c;
	}
	processFrame(c) {
		return __asyncGenerator(this, arguments, function* () {
			let F = yield __await(this.encryptIfNeeded(c));
			try {
				yield __await(yield* __asyncDelegator(__asyncValues(this.packetizer.packetize(F))));
			} catch (c) {
				throw c instanceof DataTrackPacketizerError ? DataTrackOutgoingPipelineError.packetizer(c) : c;
			}
		});
	}
	encryptIfNeeded(c) {
		return __awaiter(this, void 0, void 0, function* () {
			if (!this.e2eeManager) return c;
			let F;
			try {
				F = yield this.e2eeManager.encryptData(c.payload);
			} catch (c) {
				throw DataTrackOutgoingPipelineError.encryption(c);
			}
			return c.payload = F.payload, c.extensions.e2ee = new DataTrackE2eeExtension(F.keyIndex, F.iv), c;
		});
	}
};
DataTrackOutgoingPipeline.TRANSPORT_MTU_BYTES = 16e3;
var log = getLogger(LoggerNames.DataTracks), Descriptor = {
	pending() {
		return {
			type: "pending",
			completionFuture: new Future()
		};
	},
	active(c, F) {
		return {
			type: "active",
			info: c,
			publishState: "published",
			pipeline: new DataTrackOutgoingPipeline({
				info: c,
				e2eeManager: F
			}),
			unpublishingFuture: new Future()
		};
	}
}, PUBLISH_TIMEOUT_MILLISECONDS = 1e4, OutgoingDataTrackManager = class c extends eventsExports.EventEmitter {
	constructor(c) {
		super(), this.handleAllocator = new DataTrackHandleAllocator(), this.descriptors = /* @__PURE__ */ new Map(), this.inFlightPacketCounter = /* @__PURE__ */ new Map(), this.e2eeManager = c?.e2eeManager ?? null;
	}
	static withDescriptors(F) {
		let I = new c();
		return I.descriptors = F, I;
	}
	updateE2eeManager(c) {
		this.e2eeManager = c;
		for (let F of this.descriptors.values()) F.type === "active" && F.pipeline.updateE2eeManager(c);
	}
	getDescriptor(c) {
		return this.descriptors.get(c) ?? null;
	}
	tryProcessAndSend(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			var I, L, R, z;
			let B = this.getDescriptor(c);
			if (B?.type !== "active" || B.publishState === "unpublished") throw DataTrackPushFrameError.trackUnpublished();
			if (B.publishState === "republishing") throw DataTrackPushFrameError.dropped("Data track republishing");
			try {
				try {
					for (var V = !0, H = __asyncValues(B.pipeline.processFrame(F)), U; U = yield H.next(), I = U.done, !I; V = !0) {
						z = U.value, V = !1;
						let F = z, I = this.inFlightPacketCounter.get(c) ?? 0;
						this.inFlightPacketCounter.set(c, I + 1), I === 0 && this.emit("packetsFlushedChange", {
							handle: c,
							isFlushed: !1
						}), this.emit("packetAvailable", {
							handle: c,
							bytes: F.toBinary()
						});
					}
				} catch (c) {
					L = { error: c };
				} finally {
					try {
						!V && !I && (R = H.return) && (yield R.call(H));
					} finally {
						if (L) throw L.error;
					}
				}
			} catch (c) {
				throw DataTrackPushFrameError.dropped(c);
			}
		});
	}
	handlePacketSendComplete(c) {
		let F = (this.inFlightPacketCounter.get(c) ?? 0) - 1;
		F < 0 && (log.warn(`OutgoingDataTrackManager.handlePacketSendComplete: inFlightPacketCounter was decremented below 0 (got ${this.inFlightPacketCounter} - resetting to 0. Were more packets send than were emitted?`), F = 0), this.inFlightPacketCounter.set(c, F), F === 0 && this.emit("packetsFlushedChange", {
			handle: c,
			isFlushed: !0
		});
	}
	publishRequest(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			let I = this.handleAllocator.get();
			if (!I) throw DataTrackPublishError.limitReached();
			let L = abortSignalTimeout(PUBLISH_TIMEOUT_MILLISECONDS), R = F ? abortSignalAny([F, L]) : L;
			if (this.descriptors.has(I)) throw Error("Descriptor for handle already exists");
			let z = Descriptor.pending();
			this.descriptors.set(I, z);
			let B = () => {
				var c, F;
				let R = this.descriptors.get(I);
				if (!R) {
					log.warn(`No descriptor for ${I}`);
					return;
				}
				this.descriptors.delete(I), this.emit("sfuUnpublishRequest", { handle: I }), R.type === "pending" && ((F = (c = R.completionFuture).reject) == null || F.call(c, L.aborted ? DataTrackPublishError.timeout() : DataTrackPublishError.cancelled()));
			};
			return R.aborted ? (B(), z.completionFuture.promise.then(() => I)) : (R.addEventListener("abort", B), this.emit("sfuPublishRequest", {
				handle: I,
				name: c.name,
				usesE2ee: this.e2eeManager !== null
			}), yield z.completionFuture.promise, R.removeEventListener("abort", B), this.emit("trackPublished", { track: LocalDataTrack.withExplicitHandle(c, this, I) }), I);
		});
	}
	queryPublished() {
		return Array.from(this.descriptors.values()).filter((c) => c.type === "active").map((c) => c.info);
	}
	unpublishRequest(c) {
		return __awaiter(this, void 0, void 0, function* () {
			let F = this.descriptors.get(c);
			if (!F) {
				log.warn(`No descriptor for ${c}`);
				return;
			}
			if (F.type !== "active") {
				log.warn(`Track ${c} not active`);
				return;
			}
			this.emit("sfuUnpublishRequest", { handle: c }), yield F.unpublishingFuture.promise, this.inFlightPacketCounter.delete(c), this.emit("trackUnpublished", { sid: F.info.sid });
		});
	}
	receivedSfuPublishResponse(c, F) {
		var I, L, R, z;
		let B = this.descriptors.get(c);
		if (!B) {
			log.warn(`No descriptor for ${c}`);
			return;
		}
		switch (this.descriptors.delete(c), B.type) {
			case "pending":
				if (F.type === "ok") {
					let R = F.data;
					log.debug(`SFU accepted publish request for handle ${c}`, { sid: R.sid });
					let z = R.usesE2ee ? this.e2eeManager : null;
					this.descriptors.set(R.pubHandle, Descriptor.active(R, z)), (L = (I = B.completionFuture).resolve) == null || L.call(I);
				} else log.debug(`SFU rejected publish request for handle ${c}`, { error: F.error }), (z = (R = B.completionFuture).reject) == null || z.call(R, F.error);
				return;
			case "active":
				if (B.publishState !== "republishing") {
					log.warn(`Track ${c} already active`);
					return;
				}
				if (F.type === "error") {
					log.warn(`Republish failed for track ${c}`);
					return;
				}
				log.debug(`Track ${c} republished`), B.info.sid = F.data.sid, B.publishState = "published", this.descriptors.set(B.info.pubHandle, B);
		}
	}
	receivedSfuUnpublishResponse(c) {
		var F, I;
		let L = this.descriptors.get(c);
		if (!L) {
			log.warn(`No descriptor for ${c}`);
			return;
		}
		if (this.descriptors.delete(c), L.type !== "active") {
			log.warn(`Track ${c} not active`);
			return;
		}
		L.publishState = "unpublished", (I = (F = L.unpublishingFuture).resolve) == null || I.call(F);
	}
	sfuWillRepublishTracks() {
		var c, F;
		for (let L of this.descriptors.entries()) {
			var I = _slicedToArray(L, 2);
			let R = I[0], z = I[1];
			switch (z.type) {
				case "pending":
					this.descriptors.delete(R), (F = (c = z.completionFuture).reject) == null || F.call(c, DataTrackPublishError.disconnected());
					break;
				case "active": z.publishState = "republishing", this.emit("sfuPublishRequest", {
					handle: z.info.pubHandle,
					name: z.info.name,
					usesE2ee: z.info.usesE2ee
				});
			}
		}
	}
	reset() {
		return __awaiter(this, void 0, void 0, function* () {
			var c, F, I, L;
			this.handleAllocator.reset();
			for (let R of this.descriptors.values()) switch (R.type) {
				case "pending":
					(F = (c = R.completionFuture).reject) == null || F.call(c, DataTrackPublishError.disconnected());
					break;
				case "active":
					(L = (I = R.unpublishingFuture).resolve) == null || L.call(I), yield this.unpublishRequest(R.info.pubHandle);
					break;
			}
			this.descriptors.clear(), this.inFlightPacketCounter.clear(), this.emit("reset");
		});
	}
}, RpcError = class c extends Error {
	constructor(F, I, L, R) {
		super(I), this.code = F, this.message = truncateBytes(I, c.MAX_MESSAGE_BYTES), this.data = L ? truncateBytes(L, c.MAX_DATA_BYTES) : void 0, R?.cause !== void 0 && (this.cause = R?.cause);
	}
	static fromProto(F) {
		return new c(F.code, F.message, F.data);
	}
	toProto() {
		return new RpcError$1({
			code: this.code,
			message: this.message,
			data: this.data
		});
	}
	static builtIn(F, I, L) {
		return new c(c.ErrorCode[F], c.ErrorMessage[F], I, L);
	}
};
RpcError.MAX_MESSAGE_BYTES = 256, RpcError.MAX_DATA_BYTES = 15360, RpcError.ErrorCode = {
	APPLICATION_ERROR: 1500,
	CONNECTION_TIMEOUT: 1501,
	RESPONSE_TIMEOUT: 1502,
	RECIPIENT_DISCONNECTED: 1503,
	RESPONSE_PAYLOAD_TOO_LARGE: 1504,
	SEND_FAILED: 1505,
	UNSUPPORTED_METHOD: 1400,
	RECIPIENT_NOT_FOUND: 1401,
	REQUEST_PAYLOAD_TOO_LARGE: 1402,
	UNSUPPORTED_SERVER: 1403,
	UNSUPPORTED_VERSION: 1404
}, RpcError.ErrorMessage = {
	APPLICATION_ERROR: "Application error in method handler",
	CONNECTION_TIMEOUT: "Connection timeout",
	RESPONSE_TIMEOUT: "Response timeout",
	RECIPIENT_DISCONNECTED: "Recipient disconnected",
	RESPONSE_PAYLOAD_TOO_LARGE: "Response payload too large",
	SEND_FAILED: "Failed to send",
	UNSUPPORTED_METHOD: "Method not supported at destination",
	RECIPIENT_NOT_FOUND: "Recipient not found",
	REQUEST_PAYLOAD_TOO_LARGE: "Request payload too large",
	UNSUPPORTED_SERVER: "RPC not supported by server",
	UNSUPPORTED_VERSION: "Unsupported RPC version"
};
var MAX_V1_PAYLOAD_BYTES = 15360, RPC_REQUEST_DATA_STREAM_TOPIC = "lk.rpc_request", RPC_RESPONSE_DATA_STREAM_TOPIC = "lk.rpc_response", RpcRequestAttrs;
(function(c) {
	c.RPC_REQUEST_ID = "lk.rpc_request_id", c.RPC_REQUEST_METHOD = "lk.rpc_request_method", c.RPC_REQUEST_RESPONSE_TIMEOUT_MS = "lk.rpc_request_response_timeout_ms", c.RPC_REQUEST_VERSION = "lk.rpc_request_version";
})(RpcRequestAttrs ||= {});
var RPC_VERSION_V1 = 1, RPC_VERSION_V2 = 2;
function byteLength(c) {
	return new TextEncoder().encode(c).length;
}
function truncateBytes(c, F) {
	if (byteLength(c) <= F) return c;
	let I = 0, L = c.length, R = new TextEncoder();
	for (; I < L;) {
		let z = Math.floor((I + L + 1) / 2);
		R.encode(c.slice(0, z)).length <= F ? I = z : L = z - 1;
	}
	return c.slice(0, I);
}
var RpcClientManager = class extends eventsExports.EventEmitter {
	constructor(c, F, I, L) {
		super(), this.pendingAcks = /* @__PURE__ */ new Map(), this.pendingResponses = /* @__PURE__ */ new Map(), this.log = c, this.outgoingDataStreamManager = F, this.getRemoteParticipantClientProtocol = I, this.getServerVersion = L;
	}
	performRpc(c) {
		return __awaiter(this, arguments, void 0, function(c) {
			var F = this;
			let I = c.destinationIdentity, L = c.method, R = c.payload, z = c.responseTimeout, B = z === void 0 ? 15e3 : z;
			return function* () {
				let c = 7e3;
				c + 1e3;
				let z = F.getRemoteParticipantClientProtocol(I);
				if (byteLength(R) > MAX_V1_PAYLOAD_BYTES && z < 1) throw RpcError.builtIn("REQUEST_PAYLOAD_TOO_LARGE");
				let V = F.getServerVersion();
				if (V && compareVersions(V, "1.8.0") < 0) throw RpcError.builtIn("UNSUPPORTED_SERVER");
				let H = Math.max(B, 8e3), U = crypto.randomUUID(), W = new Future(), G = null, K = setTimeout(() => {
					var c;
					F.pendingAcks.delete(U), (c = W.reject) == null || c.call(W, RpcError.builtIn("CONNECTION_TIMEOUT")), F.pendingResponses.delete(U), G !== null && clearTimeout(G);
				}, c);
				F.pendingAcks.set(U, {
					resolve: () => {
						clearTimeout(K);
					},
					participantIdentity: I
				}), F.pendingResponses.set(U, {
					completionFuture: W,
					participantIdentity: I
				});
				let q = W.promise.finally(() => {
					G !== null && clearTimeout(G), F.pendingAcks.has(U) && (F.log.warn("RPC response received before ack", U), F.pendingAcks.delete(U), clearTimeout(K));
				});
				q.catch(() => {});
				try {
					yield F.publishRpcRequest(I, U, L, R, H, z);
				} catch (c) {
					throw clearTimeout(K), F.pendingAcks.delete(U), F.pendingResponses.delete(U), c;
				}
				return F.pendingResponses.has(U) && (G = setTimeout(() => {
					var c;
					F.pendingResponses.delete(U), (c = W.reject) == null || c.call(W, RpcError.builtIn("RESPONSE_TIMEOUT"));
				}, B)), [U, q];
			}();
		});
	}
	publishRpcRequest(c, F, I, L, R, z) {
		return __awaiter(this, void 0, void 0, function* () {
			if (z >= 1) {
				yield this.outgoingDataStreamManager.sendText(L, {
					topic: RPC_REQUEST_DATA_STREAM_TOPIC,
					destinationIdentities: [c],
					attributes: {
						[RpcRequestAttrs.RPC_REQUEST_ID]: F,
						[RpcRequestAttrs.RPC_REQUEST_METHOD]: I,
						[RpcRequestAttrs.RPC_REQUEST_RESPONSE_TIMEOUT_MS]: `${R}`,
						[RpcRequestAttrs.RPC_REQUEST_VERSION]: `${RPC_VERSION_V2}`
					}
				});
				return;
			}
			this.emit("sendDataPacket", { packet: new DataPacket({
				destinationIdentities: [c],
				kind: DataPacket_Kind.RELIABLE,
				value: {
					case: "rpcRequest",
					value: new RpcRequest({
						id: F,
						method: I,
						payload: L,
						responseTimeoutMs: R,
						version: RPC_VERSION_V1
					})
				}
			}) });
		});
	}
	handleIncomingDataStream(c, F, I) {
		return __awaiter(this, void 0, void 0, function* () {
			let L = I[RpcRequestAttrs.RPC_REQUEST_ID];
			if (!L) {
				this.log.warn(`RPC data stream malformed: ${RpcRequestAttrs.RPC_REQUEST_ID} not set.`);
				return;
			}
			let R = this.pendingResponses.get(L);
			if (R && R.participantIdentity !== F) {
				this.log.warn(`RPC response stream for ${L} arrived from unexpected sender ${F}, expected ${R.participantIdentity}. Ignoring.`);
				return;
			}
			let z;
			try {
				z = yield c.readAll();
			} catch (c) {
				this.log.warn(`Error reading RPC response payload: ${c}`), this.handleIncomingRpcResponseFailure(L, RpcError.builtIn("APPLICATION_ERROR", "Error reading RPC response payload", { cause: c }));
				return;
			}
			this.handleIncomingRpcResponseSuccess(L, z);
		});
	}
	handleIncomingRpcResponseSuccess(c, F) {
		var I, L;
		let R = this.pendingResponses.get(c);
		R ? ((L = (I = R.completionFuture).resolve) == null || L.call(I, F), this.pendingResponses.delete(c)) : this.log.error("Response received for unexpected RPC request", c);
	}
	handleIncomingRpcResponseFailure(c, F) {
		var I, L;
		let R = this.pendingResponses.get(c);
		R ? ((L = (I = R.completionFuture).reject) == null || L.call(I, F), this.pendingResponses.delete(c)) : this.log.error("Response received for unexpected RPC request", c);
	}
	handleIncomingRpcAck(c) {
		let F = this.pendingAcks.get(c);
		F ? (F.resolve(), this.pendingAcks.delete(c)) : this.log.error(`Ack received for unexpected RPC request: ${c}`);
	}
	handleParticipantDisconnected(c) {
		var F;
		for (let F of this.pendingAcks) {
			var I = _slicedToArray(F, 2);
			let L = I[0];
			I[1].participantIdentity === c && this.pendingAcks.delete(L);
		}
		for (let I of this.pendingResponses) {
			var L = _slicedToArray(I, 2);
			let z = L[0];
			var R = L[1];
			let B = R.participantIdentity, V = R.completionFuture;
			B === c && ((F = V.reject) == null || F.call(V, RpcError.builtIn("RECIPIENT_DISCONNECTED")), this.pendingResponses.delete(z));
		}
	}
}, RpcServerManager = class extends eventsExports.EventEmitter {
	constructor(c, F, I) {
		super(), this.rpcHandlers = /* @__PURE__ */ new Map(), this.log = c, this.outgoingDataStreamManager = F, this.getRemoteParticipantClientProtocol = I;
	}
	registerRpcMethod(c, F) {
		if (this.rpcHandlers.has(c)) throw Error(`RPC handler already registered for method ${c}, unregisterRpcMethod before trying to register again`);
		this.rpcHandlers.set(c, F);
	}
	unregisterRpcMethod(c) {
		this.rpcHandlers.delete(c);
	}
	handleIncomingRpcRequest(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			if (this.publishRpcAck(c, F.id), F.version !== 1) {
				this.publishRpcResponsePacket(c, F.id, null, RpcError.builtIn("UNSUPPORTED_VERSION"));
				return;
			}
			let I = this.rpcHandlers.get(F.method);
			if (!I) {
				this.publishRpcResponsePacket(c, F.id, null, RpcError.builtIn("UNSUPPORTED_METHOD"));
				return;
			}
			let L;
			try {
				L = yield I({
					requestId: F.id,
					callerIdentity: c,
					payload: F.payload,
					responseTimeout: F.responseTimeoutMs
				});
			} catch (I) {
				let L;
				I instanceof RpcError ? L = I : (this.log.warn(`Uncaught error returned by RPC handler for ${F.method}. Returning APPLICATION_ERROR instead.`, I), L = RpcError.builtIn("APPLICATION_ERROR", `Uncaught error: ${I?.message ?? I}`, { cause: I })), this.publishRpcResponsePacket(c, F.id, null, L);
				return;
			}
			yield this.publishRpcResponse(c, F.id, L ?? "");
		});
	}
	handleIncomingDataStream(c, F, I) {
		return __awaiter(this, void 0, void 0, function* () {
			let L = I[RpcRequestAttrs.RPC_REQUEST_ID], R = I[RpcRequestAttrs.RPC_REQUEST_METHOD], z = parseInt(I[RpcRequestAttrs.RPC_REQUEST_RESPONSE_TIMEOUT_MS], 10), B = parseInt(I[RpcRequestAttrs.RPC_REQUEST_VERSION], 10);
			if (!L || !R || Number.isNaN(z) || Number.isNaN(B)) {
				this.log.warn(`RPC data stream malformed: ${RpcRequestAttrs.RPC_REQUEST_ID} / ${RpcRequestAttrs.RPC_REQUEST_METHOD} / ${RpcRequestAttrs.RPC_REQUEST_RESPONSE_TIMEOUT_MS} / ${RpcRequestAttrs.RPC_REQUEST_VERSION} not set.`), this.publishRpcResponsePacket(F, L, null, RpcError.builtIn("APPLICATION_ERROR", "RPC data stream malformed"));
				return;
			}
			if (this.publishRpcAck(F, L), B !== RPC_VERSION_V2) {
				this.publishRpcResponsePacket(F, L, null, RpcError.builtIn("UNSUPPORTED_VERSION"));
				return;
			}
			let V;
			try {
				V = yield c.readAll();
			} catch (c) {
				this.log.warn(`Error reading RPC request payload: ${c}`), this.publishRpcResponsePacket(F, L, null, RpcError.builtIn("APPLICATION_ERROR", "Error reading RPC request payload", { cause: c }));
				return;
			}
			let H = this.rpcHandlers.get(R);
			if (!H) {
				this.publishRpcResponsePacket(F, L, null, RpcError.builtIn("UNSUPPORTED_METHOD"));
				return;
			}
			let U;
			try {
				U = yield H({
					requestId: L,
					callerIdentity: F,
					payload: V,
					responseTimeout: z
				});
			} catch (c) {
				let I;
				c instanceof RpcError ? I = c : (this.log.warn(`Uncaught error returned by RPC handler for ${R}. Returning APPLICATION_ERROR instead.`, c), I = RpcError.builtIn("APPLICATION_ERROR")), this.publishRpcResponsePacket(F, L, null, I);
				return;
			}
			yield this.publishRpcResponse(F, L, U ?? "");
		});
	}
	publishRpcAck(c, F) {
		this.emit("sendDataPacket", { packet: new DataPacket({
			destinationIdentities: [c],
			kind: DataPacket_Kind.RELIABLE,
			value: {
				case: "rpcAck",
				value: new RpcAck({ requestId: F })
			}
		}) });
	}
	publishRpcResponsePacket(c, F, I, L) {
		this.emit("sendDataPacket", { packet: new DataPacket({
			destinationIdentities: [c],
			kind: DataPacket_Kind.RELIABLE,
			value: {
				case: "rpcResponse",
				value: new RpcResponse({
					requestId: F,
					value: L ? {
						case: "error",
						value: L.toProto()
					} : {
						case: "payload",
						value: I ?? ""
					}
				})
			}
		}) });
	}
	publishRpcResponse(c, F, I) {
		return __awaiter(this, void 0, void 0, function* () {
			if (this.getRemoteParticipantClientProtocol(c) >= 1) {
				yield this.outgoingDataStreamManager.sendText(I, {
					topic: RPC_RESPONSE_DATA_STREAM_TOPIC,
					destinationIdentities: [c],
					attributes: { [RpcRequestAttrs.RPC_REQUEST_ID]: F }
				});
				return;
			}
			if (byteLength(I) > MAX_V1_PAYLOAD_BYTES) {
				this.log.warn(`RPC Response payload too large for request ${F}. To send larger responses, consider updating the sending client.`), this.publishRpcResponsePacket(c, F, null, RpcError.builtIn("RESPONSE_PAYLOAD_TOO_LARGE"));
				return;
			}
			this.publishRpcResponsePacket(c, F, I, null);
		});
	}
}, RemoteAudioTrack = class extends RemoteTrack {
	constructor(c, F, I, L, R, z) {
		super(c, F, Track.Kind.Audio, I, z), this.monitorReceiver = () => __awaiter(this, void 0, void 0, function* () {
			if (!this.receiver) {
				this._currentBitrate = 0;
				return;
			}
			let c = yield this.getReceiverStats();
			c && this.prevStats && this.receiver && (this._currentBitrate = computeBitrate(c, this.prevStats)), this.prevStats = c;
		}), this.audioContext = L, this.webAudioPluginNodes = [], R && (this.sinkId = R.deviceId);
	}
	setVolume(c) {
		var F;
		for (let I of this.attachedElements) this.audioContext ? (F = this.gainNode) == null || F.gain.setTargetAtTime(c, 0, .1) : I.volume = c;
		isReactNative() && this._mediaStreamTrack._setVolume(c), this.elementVolume = c;
	}
	getVolume() {
		if (this.elementVolume !== void 0) return this.elementVolume;
		if (isReactNative()) return 1;
		let c = 0;
		return this.attachedElements.forEach((F) => {
			F.volume > c && (c = F.volume);
		}), c;
	}
	setSinkId(c) {
		return __awaiter(this, void 0, void 0, function* () {
			this.sinkId = c, yield Promise.all(this.attachedElements.map((F) => {
				if (supportsSetSinkId(F)) return F.setSinkId(c);
			}));
		});
	}
	attach(c) {
		let F = this.attachedElements.length === 0;
		return c ? super.attach(c) : c = super.attach(), this.sinkId && supportsSetSinkId(c) && c.setSinkId(this.sinkId).catch((c) => {
			this.log.error("Failed to set sink id on remote audio track", c, this.logContext);
		}), this.audioContext && F && (this.log.debug("using audio context mapping", this.logContext), this.connectWebAudio(this.audioContext, c), c.volume = 0, c.muted = !0), this.elementVolume !== void 0 && this.setVolume(this.elementVolume), c;
	}
	detach(c) {
		let F;
		return c ? (F = super.detach(c), this.audioContext && (this.attachedElements.length > 0 ? this.connectWebAudio(this.audioContext, this.attachedElements[0]) : this.disconnectWebAudio())) : (F = super.detach(), this.disconnectWebAudio()), F;
	}
	setAudioContext(c) {
		this.audioContext = c, c && this.attachedElements.length > 0 ? this.connectWebAudio(c, this.attachedElements[0]) : c || this.disconnectWebAudio();
	}
	setWebAudioPlugins(c) {
		this.webAudioPluginNodes = c, this.attachedElements.length > 0 && this.audioContext && this.connectWebAudio(this.audioContext, this.attachedElements[0]);
	}
	connectWebAudio(c, F) {
		this.disconnectWebAudio(), this.sourceNode = c.createMediaStreamSource(F.srcObject);
		let I = this.sourceNode;
		this.webAudioPluginNodes.forEach((c) => {
			I.connect(c), I = c;
		}), this.gainNode = c.createGain(), I.connect(this.gainNode), this.gainNode.connect(c.destination), this.elementVolume !== void 0 && this.gainNode.gain.setTargetAtTime(this.elementVolume, 0, .1), c.state !== "running" && c.resume().then(() => {
			c.state !== "running" && this.emit(TrackEvent.AudioPlaybackFailed, /* @__PURE__ */ Error("Audio Context couldn't be started automatically"));
		}).catch((c) => {
			this.emit(TrackEvent.AudioPlaybackFailed, c);
		});
	}
	disconnectWebAudio() {
		var c, F;
		(c = this.gainNode) == null || c.disconnect(), (F = this.sourceNode) == null || F.disconnect(), this.gainNode = void 0, this.sourceNode = void 0;
	}
	getReceiverStats() {
		return __awaiter(this, void 0, void 0, function* () {
			if (!this.receiver || !this.receiver.getStats) return;
			let c = yield this.receiver.getStats(), F;
			return c.forEach((c) => {
				c.type === "inbound-rtp" && (F = {
					type: "audio",
					streamId: c.id,
					timestamp: c.timestamp,
					jitter: c.jitter,
					bytesReceived: c.bytesReceived,
					concealedSamples: c.concealedSamples,
					concealmentEvents: c.concealmentEvents,
					silentConcealedSamples: c.silentConcealedSamples,
					silentConcealmentEvents: c.silentConcealmentEvents,
					totalAudioEnergy: c.totalAudioEnergy,
					totalSamplesDuration: c.totalSamplesDuration
				});
			}), F;
		});
	}
}, TrackPublication = class extends eventsExports.EventEmitter {
	constructor(c, F, I, L) {
		super(), this.metadataMuted = !1, this.encryption = Encryption_Type.NONE, this.log = livekitLogger, this.handleMuted = () => {
			this.emit(TrackEvent.Muted);
		}, this.handleUnmuted = () => {
			this.emit(TrackEvent.Unmuted);
		}, this.log = getLogger(L?.loggerName ?? LoggerNames.Publication), this.loggerContextCb = this.loggerContextCb, this.setMaxListeners(100), this.kind = c, this.trackSid = F, this.trackName = I, this.source = Track.Source.Unknown;
	}
	setTrack(c) {
		this.track && (this.track.off(TrackEvent.Muted, this.handleMuted), this.track.off(TrackEvent.Unmuted, this.handleUnmuted)), this.track = c, c && (c.on(TrackEvent.Muted, this.handleMuted), c.on(TrackEvent.Unmuted, this.handleUnmuted));
	}
	get logContext() {
		return Object.assign(Object.assign({}, this.loggerContextCb?.call(this)), getLogContextFromTrack(this));
	}
	get isMuted() {
		return this.metadataMuted;
	}
	get isEnabled() {
		return !0;
	}
	get isSubscribed() {
		return this.track !== void 0;
	}
	get isEncrypted() {
		return this.encryption !== Encryption_Type.NONE;
	}
	get audioTrack() {
		if (isAudioTrack(this.track)) return this.track;
	}
	get videoTrack() {
		if (isVideoTrack(this.track)) return this.track;
	}
	updateInfo(c) {
		this.trackSid = c.sid, this.trackName = c.name, this.source = Track.sourceFromProto(c.source), this.mimeType = c.mimeType, this.kind === Track.Kind.Video && c.width > 0 && (this.dimensions = {
			width: c.width,
			height: c.height
		}, this.simulcasted = c.simulcast), this.encryption = c.encryption, this.trackInfo = c, this.log.debug("update publication info", Object.assign(Object.assign({}, this.logContext), { info: c }));
	}
};
(function(c) {
	(function(c) {
		c.Desired = "desired", c.Subscribed = "subscribed", c.Unsubscribed = "unsubscribed";
	})(c.SubscriptionStatus ||= {}), (function(c) {
		c.Allowed = "allowed", c.NotAllowed = "not_allowed";
	})(c.PermissionStatus ||= {});
})(TrackPublication ||= {});
var LocalTrackPublication = class extends TrackPublication {
	get isUpstreamPaused() {
		return this.track?.isUpstreamPaused;
	}
	constructor(c, F, I, L) {
		super(c, F.sid, F.name, L), this.track = void 0, this.handleTrackEnded = () => {
			this.emit(TrackEvent.Ended);
		}, this.handleCpuConstrained = () => {
			this.track && isVideoTrack(this.track) && this.emit(TrackEvent.CpuConstrained, this.track);
		}, this.updateInfo(F), this.setTrack(I);
	}
	setTrack(c) {
		this.track && (this.track.off(TrackEvent.Ended, this.handleTrackEnded), this.track.off(TrackEvent.CpuConstrained, this.handleCpuConstrained)), super.setTrack(c), c && (c.on(TrackEvent.Ended, this.handleTrackEnded), c.on(TrackEvent.CpuConstrained, this.handleCpuConstrained));
	}
	get isMuted() {
		return this.track ? this.track.isMuted : super.isMuted;
	}
	get audioTrack() {
		return super.audioTrack;
	}
	get videoTrack() {
		return super.videoTrack;
	}
	get isLocal() {
		return !0;
	}
	mute() {
		return __awaiter(this, void 0, void 0, function* () {
			return this.track?.mute();
		});
	}
	unmute() {
		return __awaiter(this, void 0, void 0, function* () {
			return this.track?.unmute();
		});
	}
	pauseUpstream() {
		return __awaiter(this, void 0, void 0, function* () {
			yield this.track?.pauseUpstream();
		});
	}
	resumeUpstream() {
		return __awaiter(this, void 0, void 0, function* () {
			yield this.track?.resumeUpstream();
		});
	}
	getTrackFeatures() {
		if (isAudioTrack(this.track)) {
			let c = this.track.getSourceTrackSettings(), F = /* @__PURE__ */ new Set();
			return c.autoGainControl && F.add(AudioTrackFeature.TF_AUTO_GAIN_CONTROL), c.echoCancellation && F.add(AudioTrackFeature.TF_ECHO_CANCELLATION), c.noiseSuppression && F.add(AudioTrackFeature.TF_NOISE_SUPPRESSION), c.channelCount && c.channelCount > 1 && F.add(AudioTrackFeature.TF_STEREO), this.options?.dtx || F.add(AudioTrackFeature.TF_NO_DTX), this.track.enhancedNoiseCancellation && F.add(AudioTrackFeature.TF_ENHANCED_NOISE_CANCELLATION), Array.from(F.values());
		} else return [];
	}
};
function createLocalTracks(c, F) {
	return __awaiter(this, void 0, void 0, function* () {
		c ??= {};
		let I = !1, L = extractProcessorsFromOptions(c), R = L.audioProcessor, z = L.videoProcessor, B = L.optionsWithoutProcessor, V = B.audio, H = B.video;
		if (R && typeof B.audio == "object" && (B.audio.processor = R), z && typeof B.video == "object" && (B.video.processor = z), c.audio && typeof B.audio == "object" && typeof B.audio.deviceId == "string") {
			let c = B.audio.deviceId;
			B.audio.deviceId = { exact: c }, I = !0, V = Object.assign(Object.assign({}, B.audio), { deviceId: { ideal: c } });
		}
		if (B.video && typeof B.video == "object" && typeof B.video.deviceId == "string") {
			let c = B.video.deviceId;
			B.video.deviceId = { exact: c }, I = !0, H = Object.assign(Object.assign({}, B.video), { deviceId: { ideal: c } });
		}
		B.audio === !0 ? B.audio = { deviceId: "default" } : typeof B.audio == "object" && B.audio !== null && (B.audio = Object.assign(Object.assign({}, B.audio), { deviceId: B.audio.deviceId || "default" })), B.video === !0 ? B.video = { deviceId: "default" } : typeof B.video == "object" && !B.video.deviceId && (B.video.deviceId = "default");
		let U = constraintsForOptions(mergeDefaultOptions(B, audioDefaults, videoDefaults)), W = navigator.mediaDevices.getUserMedia(U);
		B.audio && (DeviceManager.userMediaPromiseMap.set("audioinput", W), W.catch(() => DeviceManager.userMediaPromiseMap.delete("audioinput"))), B.video && (DeviceManager.userMediaPromiseMap.set("videoinput", W), W.catch(() => DeviceManager.userMediaPromiseMap.delete("videoinput")));
		try {
			let c = yield W;
			return yield Promise.all(c.getTracks().map((I) => __awaiter(this, void 0, void 0, function* () {
				let L = I.kind === "audio", B, V = L ? U.audio : U.video;
				typeof V != "boolean" && (B = V);
				let H = I.getSettings().deviceId;
				B?.deviceId && unwrapConstraint(B.deviceId) !== H ? B.deviceId = H : B ||= { deviceId: H };
				let W = mediaTrackToLocalTrack(I, B, F);
				return W.kind === Track.Kind.Video ? W.source = Track.Source.Camera : W.kind === Track.Kind.Audio && (W.source = Track.Source.Microphone), W.mediaStream = c, isAudioTrack(W) && R ? yield W.setProcessor(R) : isVideoTrack(W) && z && (yield W.setProcessor(z)), W;
			})));
		} catch (L) {
			if (!I) throw L;
			return createLocalTracks(Object.assign(Object.assign({}, c), {
				audio: V,
				video: H
			}), F);
		}
	});
}
var ConnectionQuality;
(function(c) {
	c.Excellent = "excellent", c.Good = "good", c.Poor = "poor", c.Lost = "lost", c.Unknown = "unknown";
})(ConnectionQuality ||= {});
function qualityFromProto(c) {
	switch (c) {
		case ConnectionQuality$1.EXCELLENT: return ConnectionQuality.Excellent;
		case ConnectionQuality$1.GOOD: return ConnectionQuality.Good;
		case ConnectionQuality$1.POOR: return ConnectionQuality.Poor;
		case ConnectionQuality$1.LOST: return ConnectionQuality.Lost;
		default: return ConnectionQuality.Unknown;
	}
}
var Participant = class extends eventsExports.EventEmitter {
	get logContext() {
		var c;
		return Object.assign({}, ((c = this.loggerOptions)?.loggerContextCb)?.call(c));
	}
	get isEncrypted() {
		return this.trackPublications.size > 0 && Array.from(this.trackPublications.values()).every((c) => c.isEncrypted);
	}
	get isAgent() {
		return this.permissions?.agent || this.kind === ParticipantInfo_Kind.AGENT;
	}
	get isActive() {
		return this.participantInfo?.state === ParticipantInfo_State.ACTIVE;
	}
	get kind() {
		return this._kind;
	}
	get attributes() {
		return Object.freeze(Object.assign({}, this._attributes));
	}
	constructor(c, F, I, L, R, z) {
		let B = arguments.length > 6 && arguments[6] !== void 0 ? arguments[6] : ParticipantInfo_Kind.STANDARD;
		super(), this.audioLevel = 0, this.isSpeaking = !1, this._connectionQuality = ConnectionQuality.Unknown, this.log = livekitLogger, this.loggerOptions = z, this.log = getLogger(z?.loggerName ?? LoggerNames.Participant, () => this.logContext), this.setMaxListeners(100), this.sid = c, this.identity = F, this.name = I, this.metadata = L, this.audioTrackPublications = /* @__PURE__ */ new Map(), this.videoTrackPublications = /* @__PURE__ */ new Map(), this.trackPublications = /* @__PURE__ */ new Map(), this._kind = B, this._attributes = R ?? {};
	}
	getTrackPublications() {
		return Array.from(this.trackPublications.values());
	}
	getTrackPublication(c) {
		for (let F of this.trackPublications) {
			let I = _slicedToArray(F, 2)[1];
			if (I.source === c) return I;
		}
	}
	getTrackPublicationByName(c) {
		for (let F of this.trackPublications) {
			let I = _slicedToArray(F, 2)[1];
			if (I.trackName === c) return I;
		}
	}
	waitUntilActive() {
		return this.isActive ? Promise.resolve() : this.activeFuture ? this.activeFuture.promise : (this.activeFuture = new Future(), this.once(ParticipantEvent.Active, () => {
			var c, F;
			(F = (c = this.activeFuture)?.resolve) == null || F.call(c), this.activeFuture = void 0;
		}), this.activeFuture.promise);
	}
	get connectionQuality() {
		return this._connectionQuality;
	}
	get isCameraEnabled() {
		return !(this.getTrackPublication(Track.Source.Camera)?.isMuted ?? !0);
	}
	get isMicrophoneEnabled() {
		return !(this.getTrackPublication(Track.Source.Microphone)?.isMuted ?? !0);
	}
	get isScreenShareEnabled() {
		return !!this.getTrackPublication(Track.Source.ScreenShare);
	}
	get isLocal() {
		return !1;
	}
	get joinedAt() {
		return this.participantInfo ? /* @__PURE__ */ new Date(Number.parseInt(this.participantInfo.joinedAt.toString()) * 1e3) : /* @__PURE__ */ new Date();
	}
	updateInfo(c) {
		return this.participantInfo && this.participantInfo.sid === c.sid && this.participantInfo.version > c.version ? !1 : (this.identity = c.identity, this.sid = c.sid, this._setName(c.name), this._setMetadata(c.metadata), this._setAttributes(c.attributes), c.state === ParticipantInfo_State.ACTIVE && this.participantInfo?.state !== ParticipantInfo_State.ACTIVE && this.emit(ParticipantEvent.Active), c.permission && this.setPermissions(c.permission), this.participantInfo = c, !0);
	}
	_setMetadata(c) {
		let F = this.metadata !== c, I = this.metadata;
		this.metadata = c, F && this.emit(ParticipantEvent.ParticipantMetadataChanged, I);
	}
	_setName(c) {
		let F = this.name !== c;
		this.name = c, F && this.emit(ParticipantEvent.ParticipantNameChanged, c);
	}
	_setAttributes(c) {
		let F = diffAttributes(this.attributes, c);
		this._attributes = c, Object.keys(F).length > 0 && this.emit(ParticipantEvent.AttributesChanged, F);
	}
	setPermissions(c) {
		let F = this.permissions, I = c.canPublish !== this.permissions?.canPublish || c.canSubscribe !== this.permissions?.canSubscribe || c.canPublishData !== this.permissions?.canPublishData || c.hidden !== this.permissions?.hidden || c.recorder !== this.permissions?.recorder || c.canPublishSources.length !== this.permissions.canPublishSources.length || c.canPublishSources.some((c, F) => c !== this.permissions?.canPublishSources[F]) || c.canSubscribeMetrics !== this.permissions?.canSubscribeMetrics;
		return this.permissions = c, I && this.emit(ParticipantEvent.ParticipantPermissionsChanged, F), I;
	}
	setIsSpeaking(c) {
		c !== this.isSpeaking && (this.isSpeaking = c, c && (this.lastSpokeAt = /* @__PURE__ */ new Date()), this.emit(ParticipantEvent.IsSpeakingChanged, c));
	}
	setConnectionQuality(c) {
		let F = this._connectionQuality;
		this._connectionQuality = qualityFromProto(c), F !== this._connectionQuality && this.emit(ParticipantEvent.ConnectionQualityChanged, this._connectionQuality);
	}
	setDisconnected() {
		var c, F;
		this.activeFuture &&= ((F = (c = this.activeFuture).reject) == null || F.call(c, /* @__PURE__ */ Error("Participant disconnected")), void 0);
	}
	setAudioContext(c) {
		this.audioContext = c, this.audioTrackPublications.forEach((F) => isAudioTrack(F.track) && F.track.setAudioContext(c));
	}
	addTrackPublication(c) {
		this.log.debug("adding track publication", {
			trackSid: c.trackSid,
			source: c.source,
			kind: c.kind
		}), c.on(TrackEvent.Muted, () => {
			this.emit(ParticipantEvent.TrackMuted, c);
		}), c.on(TrackEvent.Unmuted, () => {
			this.emit(ParticipantEvent.TrackUnmuted, c);
		});
		let F = c;
		switch (F.track && (F.track.sid = c.trackSid), this.trackPublications.set(c.trackSid, c), c.kind) {
			case Track.Kind.Audio:
				this.audioTrackPublications.set(c.trackSid, c);
				break;
			case Track.Kind.Video:
				this.videoTrackPublications.set(c.trackSid, c);
				break;
		}
	}
};
function trackPermissionToProto(c) {
	if (!c.participantSid && !c.participantIdentity) throw Error("Invalid track permission, must provide at least one of participantIdentity and participantSid");
	return new TrackPermission({
		participantIdentity: c.participantIdentity ?? "",
		participantSid: c.participantSid ?? "",
		allTracks: c.allowAll ?? !1,
		trackSids: c.allowedTrackSids || []
	});
}
var LocalParticipant = class extends Participant {
	constructor(c, F, I, L, z, B, V, H) {
		super(c, F, void 0, void 0, void 0, {
			loggerName: L.loggerName,
			loggerContextCb: () => this.engine.logContext
		}), this.pendingPublishing = /* @__PURE__ */ new Set(), this.pendingPublishPromises = /* @__PURE__ */ new Map(), this.participantTrackPermissions = [], this.allParticipantsAllowedToSubscribe = !0, this.encryptionType = Encryption_Type.NONE, this.e2eeStateMutex = new _(), this.enabledPublishVideoCodecs = [], this.handleReconnecting = () => {
			this.reconnectFuture ||= new Future();
		}, this.handleReconnected = () => {
			var c, F;
			(F = (c = this.reconnectFuture)?.resolve) == null || F.call(c), this.reconnectFuture = void 0, this.updateTrackSubscriptionPermissions();
		}, this.handleClosing = () => {
			var c, F, I, L, R, z;
			this.reconnectFuture &&= (this.reconnectFuture.promise.catch((c) => this.log.warn(c.message)), (F = (c = this.reconnectFuture)?.reject) == null || F.call(c, /* @__PURE__ */ Error("Got disconnected during reconnection attempt")), void 0), this.signalConnectedFuture &&= ((L = (I = this.signalConnectedFuture).reject) == null || L.call(I, /* @__PURE__ */ Error("Got disconnected without signal connected")), void 0), (z = (R = this.activeAgentFuture)?.reject) == null || z.call(R, /* @__PURE__ */ Error("Got disconnected without active agent present")), this.activeAgentFuture = void 0, this.firstActiveAgent = void 0;
		}, this.handleSignalConnected = (c) => {
			var F, I;
			c.participant && this.updateInfo(c.participant), this.signalConnectedFuture ||= new Future(), (I = (F = this.signalConnectedFuture).resolve) == null || I.call(F);
		}, this.handleSignalRequestResponse = (c) => {
			let F = c.requestId, I = c.reason, L = c.message, R = this.pendingSignalRequests.get(F);
			switch (R && (I !== RequestResponse_Reason.OK && R.reject(new SignalRequestError(L, I)), this.pendingSignalRequests.delete(F)), c.request.case) {
				case "publishDataTrack": {
					let F;
					switch (c.reason) {
						case RequestResponse_Reason.NOT_ALLOWED:
							F = DataTrackPublishError.notAllowed(c.message);
							break;
						case RequestResponse_Reason.DUPLICATE_NAME:
							F = DataTrackPublishError.duplicateName(c.message);
							break;
						case RequestResponse_Reason.INVALID_NAME:
							F = DataTrackPublishError.invalidName(c.message);
							break;
						case RequestResponse_Reason.LIMIT_EXCEEDED:
							F = DataTrackPublishError.limitReached(c.message);
							break;
						default:
							F = DataTrackPublishError.unknown(c.reason, c.message);
							break;
					}
					this.roomOutgoingDataTrackManager.receivedSfuPublishResponse(c.request.value.pubHandle, {
						type: "error",
						error: F
					});
					break;
				}
			}
		}, this.updateTrackSubscriptionPermissions = () => {
			this.log.debug("updating track subscription permissions", {
				allParticipantsAllowed: this.allParticipantsAllowedToSubscribe,
				participantTrackPermissions: this.participantTrackPermissions
			}), this.engine.client.sendUpdateSubscriptionPermissions(this.allParticipantsAllowedToSubscribe, this.participantTrackPermissions.map((c) => trackPermissionToProto(c)));
		}, this.onTrackUnmuted = (c) => {
			this.onTrackMuted(c, c.isUpstreamPaused);
		}, this.onTrackMuted = (c, F) => {
			if (F === void 0 && (F = !0), !c.sid) {
				this.log.error("could not update mute status for unpublished track", getLogContextFromTrack(c));
				return;
			}
			this.engine.updateMuteStatus(c.sid, F);
		}, this.onTrackUpstreamPaused = (c) => {
			this.log.debug("upstream paused", getLogContextFromTrack(c)), this.onTrackMuted(c, !0);
		}, this.onTrackUpstreamResumed = (c) => {
			this.log.debug("upstream resumed", getLogContextFromTrack(c)), this.onTrackMuted(c, c.isMuted);
		}, this.onTrackFeatureUpdate = (c) => {
			let F = this.audioTrackPublications.get(c.sid);
			if (!F) {
				this.log.warn(`Could not update local audio track settings, missing publication for track ${c.sid}`);
				return;
			}
			this.engine.client.sendUpdateLocalAudioTrack(F.trackSid, F.getTrackFeatures());
		}, this.onTrackCpuConstrained = (c, F) => {
			this.log.debug("track cpu constrained", getLogContextFromTrack(F)), this.emit(ParticipantEvent.LocalTrackCpuConstrained, c, F);
		}, this.handleSubscribedQualityUpdate = (c) => __awaiter(this, void 0, void 0, function* () {
			var F, I, L, R;
			if (!this.roomOptions?.dynacast) return;
			let z = this.videoTrackPublications.get(c.trackSid);
			if (!z) {
				this.log.warn("received subscribed quality update for unknown track", { trackSid: c.trackSid });
				return;
			}
			if (!z.videoTrack) return;
			let B = yield z.videoTrack.setPublishingCodecs(c.subscribedCodecs);
			try {
				for (var V = !0, H = __asyncValues(B), U; U = yield H.next(), F = U.done, !F; V = !0) {
					R = U.value, V = !1;
					let c = R;
					isBackupCodec(c) && (this.log.debug(`publish ${c} for ${z.videoTrack.sid}`, getLogContextFromTrack(z)), yield this.publishAdditionalCodecForTrack(z.videoTrack, c, z.options));
				}
			} catch (c) {
				I = { error: c };
			} finally {
				try {
					!V && !F && (L = H.return) && (yield L.call(H));
				} finally {
					if (I) throw I.error;
				}
			}
		}), this.handleLocalTrackUnpublished = (c) => {
			let F = this.trackPublications.get(c.trackSid);
			if (!F) {
				this.log.warn("received unpublished event for unknown track", { trackSid: c.trackSid });
				return;
			}
			this.unpublishTrack(F.track);
		}, this.handleTrackEnded = (c) => __awaiter(this, void 0, void 0, function* () {
			if (c.source === Track.Source.ScreenShare || c.source === Track.Source.ScreenShareAudio) this.log.debug("unpublishing local track due to TrackEnded", getLogContextFromTrack(c)), this.unpublishTrack(c);
			else if (c.isUserProvided) yield c.mute();
			else if (isLocalAudioTrack(c) || isLocalVideoTrack(c)) try {
				if (isWeb()) try {
					let F = yield navigator == null ? void 0 : navigator.permissions.query({ name: c.source === Track.Source.Camera ? "camera" : "microphone" });
					if (F && F.state === "denied") throw this.log.warn(`user has revoked access to ${c.source}`, getLogContextFromTrack(c)), F.onchange = () => {
						F.state !== "denied" && (c.isMuted || c.restartTrack(), F.onchange = null);
					}, Error("GetUserMedia Permission denied");
				} catch {}
				c.isMuted || (this.log.debug("track ended, attempting to use a different device", getLogContextFromTrack(c)), isLocalAudioTrack(c) ? yield c.restartTrack({ deviceId: "default" }) : yield c.restartTrack());
			} catch {
				this.log.warn("could not restart track, muting instead", getLogContextFromTrack(c)), yield c.mute();
			}
		}), this.audioTrackPublications = /* @__PURE__ */ new Map(), this.videoTrackPublications = /* @__PURE__ */ new Map(), this.trackPublications = /* @__PURE__ */ new Map(), this.engine = I, this.roomOptions = L, this.setupEngine(I), this.activeDeviceMap = new Map([
			["audioinput", "default"],
			["videoinput", "default"],
			["audiooutput", "default"]
		]), this.pendingSignalRequests = /* @__PURE__ */ new Map(), this.roomOutgoingDataStreamManager = z, this.roomOutgoingDataTrackManager = B, this.rpcClientManager = V, this.rpcServerManager = H;
	}
	get lastCameraError() {
		return this.cameraError;
	}
	get lastMicrophoneError() {
		return this.microphoneError;
	}
	get isE2EEEnabled() {
		return this.encryptionType !== Encryption_Type.NONE;
	}
	getTrackPublication(c) {
		let F = super.getTrackPublication(c);
		if (F) return F;
	}
	getTrackPublicationByName(c) {
		let F = super.getTrackPublicationByName(c);
		if (F) return F;
	}
	setupEngine(c) {
		this.engine = c, this.engine.on(EngineEvent.RemoteMute, (c, F) => {
			let I = this.trackPublications.get(c);
			!I || !I.track || (F ? I.mute() : I.unmute());
		}), this.signalConnectedFuture?.isResolved && (this.signalConnectedFuture = void 0), this.engine.on(EngineEvent.Connected, this.handleReconnected).on(EngineEvent.SignalConnected, this.handleSignalConnected).on(EngineEvent.SignalRestarted, this.handleReconnected).on(EngineEvent.SignalResumed, this.handleReconnected).on(EngineEvent.Restarting, this.handleReconnecting).on(EngineEvent.Resuming, this.handleReconnecting).on(EngineEvent.LocalTrackUnpublished, this.handleLocalTrackUnpublished).on(EngineEvent.SubscribedQualityUpdate, this.handleSubscribedQualityUpdate).on(EngineEvent.Closing, this.handleClosing).on(EngineEvent.SignalRequestResponse, this.handleSignalRequestResponse);
	}
	setMetadata(c) {
		return __awaiter(this, void 0, void 0, function* () {
			yield this.requestMetadataUpdate({ metadata: c });
		});
	}
	setName(c) {
		return __awaiter(this, void 0, void 0, function* () {
			yield this.requestMetadataUpdate({ name: c });
		});
	}
	setAttributes(c) {
		return __awaiter(this, void 0, void 0, function* () {
			yield this.requestMetadataUpdate({ attributes: c });
		});
	}
	requestMetadataUpdate(c) {
		return __awaiter(this, arguments, void 0, function(c) {
			var F = this;
			let I = c.metadata, L = c.name, R = c.attributes;
			return function* () {
				return new TypedPromise((c, z) => __awaiter(F, void 0, void 0, function* () {
					try {
						let F = !1, B = yield this.engine.client.sendUpdateLocalMetadata(I ?? this.metadata ?? "", L ?? this.name ?? "", R), V = performance.now();
						for (this.pendingSignalRequests.set(B, {
							resolve: c,
							reject: (c) => {
								z(c), F = !0;
							},
							values: {
								name: L,
								metadata: I,
								attributes: R
							}
						}); performance.now() - V < 5e3 && !F;) {
							if ((!L || this.name === L) && (!I || this.metadata === I) && (!R || Object.entries(R).every((c) => {
								let F = _slicedToArray(c, 2), I = F[0], L = F[1];
								return this.attributes[I] === L || L === "" && !this.attributes[I];
							}))) {
								this.pendingSignalRequests.delete(B), c();
								return;
							}
							yield sleep(50);
						}
						z(new SignalRequestError("Request to update local metadata timed out", "TimeoutError"));
					} catch (c) {
						c instanceof Error ? z(c) : z(Error(String(c)));
					}
				}));
			}();
		});
	}
	setCameraEnabled(c, F, I) {
		return this.setTrackEnabled(Track.Source.Camera, c, F, I);
	}
	setMicrophoneEnabled(c, F, I) {
		return this.setTrackEnabled(Track.Source.Microphone, c, F, I);
	}
	setScreenShareEnabled(c, F, I) {
		return this.setTrackEnabled(Track.Source.ScreenShare, c, F, I);
	}
	setE2EEEnabled(c) {
		return __awaiter(this, void 0, void 0, function* () {
			let F = yield this.e2eeStateMutex.lock();
			try {
				if (this.encryptionType = c ? Encryption_Type.GCM : Encryption_Type.NONE, yield Promise.all(this.pendingPublishPromises.values()), this.trackPublications.size === 0 || Array.from(this.trackPublications.values()).every((F) => F.isEncrypted === c)) return;
				yield this.republishAllTracks(void 0, !1);
			} finally {
				F();
			}
		});
	}
	setTrackEnabled(c, F, I, L) {
		return __awaiter(this, void 0, void 0, function* () {
			this.log.debug("setTrackEnabled", {
				source: c,
				enabled: F
			}), this.republishPromise && (yield this.republishPromise);
			let R = this.getTrackPublication(c);
			if (F) if (R) yield R.unmute();
			else {
				let F;
				if (this.pendingPublishing.has(c)) {
					let F = yield this.waitForPendingPublicationOfSource(c);
					return F || this.log.info("waiting for pending publication promise timed out", { source: c }), yield F?.unmute(), F;
				}
				this.pendingPublishing.add(c);
				try {
					switch (c) {
						case Track.Source.Camera:
							F = yield this.createTracks({ video: I ?? !0 });
							break;
						case Track.Source.Microphone:
							F = yield this.createTracks({ audio: I ?? !0 });
							break;
						case Track.Source.ScreenShare:
							F = yield this.createScreenTracks(Object.assign({}, I));
							break;
						default: throw new TrackInvalidError(c);
					}
				} catch (I) {
					throw F?.forEach((c) => {
						c.stop();
					}), I instanceof Error && this.emit(ParticipantEvent.MediaDevicesError, I, sourceToKind(c)), this.pendingPublishing.delete(c), I;
				}
				for (let L of F) {
					let F = Object.assign(Object.assign({}, this.roomOptions.publishDefaults), I);
					c === Track.Source.Microphone && isAudioTrack(L) && F.preConnectBuffer && (this.log.info("starting preconnect buffer for microphone"), L.startPreConnectBuffer());
				}
				try {
					let c = [];
					for (let I of F) this.log.info("publishing track", getLogContextFromTrack(I)), c.push(this.publishTrack(I, L));
					R = _slicedToArray(yield Promise.all(c), 1)[0];
				} catch (c) {
					throw F?.forEach((c) => {
						c.stop();
					}), c;
				} finally {
					this.pendingPublishing.delete(c);
				}
			}
			else if (!R?.track && this.pendingPublishing.has(c) && (R = yield this.waitForPendingPublicationOfSource(c), R || this.log.info("waiting for pending publication promise timed out", { source: c })), R && R.track) if (c === Track.Source.ScreenShare) {
				let c = [this.unpublishTrack(R.track)], F = this.getTrackPublication(Track.Source.ScreenShareAudio);
				F && F.track && c.push(this.unpublishTrack(F.track)), R = _slicedToArray(yield Promise.all(c), 1)[0];
			} else yield R.mute();
			return R;
		});
	}
	enableCameraAndMicrophone() {
		return __awaiter(this, void 0, void 0, function* () {
			if (!(this.pendingPublishing.has(Track.Source.Camera) || this.pendingPublishing.has(Track.Source.Microphone))) {
				this.pendingPublishing.add(Track.Source.Camera), this.pendingPublishing.add(Track.Source.Microphone);
				try {
					let c = yield this.createTracks({
						audio: !0,
						video: !0
					});
					yield Promise.all(c.map((c) => this.publishTrack(c)));
				} finally {
					this.pendingPublishing.delete(Track.Source.Camera), this.pendingPublishing.delete(Track.Source.Microphone);
				}
			}
		});
	}
	createTracks(c) {
		return __awaiter(this, void 0, void 0, function* () {
			c ??= {};
			let F = mergeDefaultOptions(c, this.roomOptions?.audioCaptureDefaults, this.roomOptions?.videoCaptureDefaults);
			try {
				return (yield createLocalTracks(F, {
					loggerName: this.roomOptions.loggerName,
					loggerContextCb: () => this.logContext
				})).map((c) => (isAudioTrack(c) && (this.microphoneError = void 0, c.setAudioContext(this.audioContext), c.source = Track.Source.Microphone, this.emit(ParticipantEvent.AudioStreamAcquired)), isVideoTrack(c) && (this.cameraError = void 0, c.source = Track.Source.Camera), c));
			} catch (F) {
				throw F instanceof Error && (c.audio && (this.microphoneError = F), c.video && (this.cameraError = F)), F;
			}
		});
	}
	createScreenTracks(c) {
		return __awaiter(this, void 0, void 0, function* () {
			if (c === void 0 && (c = {}), navigator.mediaDevices.getDisplayMedia === void 0) throw new DeviceUnsupportedError("getDisplayMedia not supported");
			c.resolution === void 0 && !isSafari17Based() && (c.resolution = ScreenSharePresets.h1080fps30.resolution);
			let F = screenCaptureToDisplayMediaStreamOptions(c), I = yield navigator.mediaDevices.getDisplayMedia(F), L = I.getVideoTracks();
			if (L.length === 0) throw new TrackInvalidError("no video track found");
			let R = new LocalVideoTrack(L[0], void 0, !1, {
				loggerName: this.roomOptions.loggerName,
				loggerContextCb: () => this.logContext
			});
			R.source = Track.Source.ScreenShare, c.contentHint && (R.mediaStreamTrack.contentHint = c.contentHint);
			let z = [R];
			if (I.getAudioTracks().length > 0) {
				this.emit(ParticipantEvent.AudioStreamAcquired);
				let c = new LocalAudioTrack(I.getAudioTracks()[0], void 0, !1, this.audioContext, {
					loggerName: this.roomOptions.loggerName,
					loggerContextCb: () => this.logContext
				});
				c.source = Track.Source.ScreenShareAudio, z.push(c);
			}
			return z;
		});
	}
	publishTrack(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			return this.publishOrRepublishTrack(c, F);
		});
	}
	waitForNextEngineRestart() {
		let c = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : 15e3;
		return new Promise((F, I) => {
			let L = () => {
				clearTimeout(B), this.engine.off(EngineEvent.Restarted, R), this.engine.off(EngineEvent.Closing, z);
			}, R = () => {
				L(), F();
			}, z = () => {
				L(), I(/* @__PURE__ */ Error("engine closed before restart completed"));
			}, B = setTimeout(() => {
				L(), I(/* @__PURE__ */ Error("timed out waiting for engine restart"));
			}, c);
			this.engine.once(EngineEvent.Restarted, R), this.engine.once(EngineEvent.Closing, z);
		});
	}
	publishOrRepublishTrack(c, F) {
		return __awaiter(this, arguments, void 0, function(c, F) {
			var I = this;
			let L = arguments.length > 2 && arguments[2] !== void 0 ? arguments[2] : !1, R = arguments.length > 3 && arguments[3] !== void 0 ? arguments[3] : !1;
			return function* () {
				isLocalAudioTrack(c) && c.setAudioContext(I.audioContext), yield I.reconnectFuture?.promise, I.republishPromise && !L && (yield I.republishPromise), isLocalTrack(c) && I.pendingPublishPromises.has(c) && (yield I.pendingPublishPromises.get(c));
				let z;
				if (c instanceof MediaStreamTrack) z = c.getConstraints();
				else {
					z = c.constraints;
					let F;
					switch (c.source) {
						case Track.Source.Microphone:
							F = "audioinput";
							break;
						case Track.Source.Camera: F = "videoinput";
					}
					F && I.activeDeviceMap.has(F) && (z = Object.assign(Object.assign({}, z), { deviceId: I.activeDeviceMap.get(F) }));
				}
				if (c instanceof MediaStreamTrack) switch (c.kind) {
					case "audio":
						c = new LocalAudioTrack(c, z, !0, I.audioContext, {
							loggerName: I.roomOptions.loggerName,
							loggerContextCb: () => I.logContext
						});
						break;
					case "video":
						c = new LocalVideoTrack(c, z, !0, {
							loggerName: I.roomOptions.loggerName,
							loggerContextCb: () => I.logContext
						});
						break;
					default: throw new TrackInvalidError(`unsupported MediaStreamTrack kind ${c.kind}`);
				}
				else c.updateLoggerOptions({
					loggerName: I.roomOptions.loggerName,
					loggerContextCb: () => I.logContext
				});
				let B;
				if (I.trackPublications.forEach((F) => {
					F.track && F.track === c && (B = F);
				}), B) return I.log.warn("track has already been published, skipping", getLogContextFromTrack(B)), B;
				let V = Object.assign(Object.assign({}, I.roomOptions.publishDefaults), F), H = "channelCount" in c.mediaStreamTrack.getSettings() && c.mediaStreamTrack.getSettings().channelCount === 2 || c.mediaStreamTrack.getConstraints().channelCount === 2, U = V.forceStereo ?? H;
				U && (V.dtx === void 0 && I.log.debug("Opus DTX will be disabled for stereo tracks by default. Enable them explicitly to make it work.", getLogContextFromTrack(c)), V.red === void 0 && I.log.debug("Opus RED will be disabled for stereo tracks by default. Enable them explicitly to make it work."), V.dtx ??= !1, V.red ??= !1), !isE2EESimulcastSupported() && I.roomOptions.e2ee && (I.log.info("End-to-end encryption is set up, simulcast publishing will be disabled on Safari versions and iOS browsers running iOS < v17.2"), V.simulcast = !1), V.source && (c.source = V.source);
				let W = new Promise((F, L) => __awaiter(I, void 0, void 0, function* () {
					try {
						if (this.engine.client.currentState !== SignalConnectionState.CONNECTED) {
							this.log.debug("deferring track publication until signal is connected", { track: getLogContextFromTrack(c) });
							let I = !1, R = setTimeout(() => {
								I = !0, c.stop(), L(new PublishTrackError("publishing rejected as engine not connected within timeout", 408));
							}, 15e3);
							if (yield this.waitUntilEngineConnected(), clearTimeout(R), I) return;
							F(yield this.publish(c, V, U));
						} else try {
							F(yield this.publish(c, V, U));
						} catch (c) {
							L(c);
						}
					} catch (c) {
						L(c);
					}
				}));
				I.pendingPublishPromises.set(c, W);
				try {
					return yield W;
				} catch (z) {
					if (!R && z instanceof NegotiationError) return I.log.warn("negotiation due to track publish failed, retrying after reconnect", { error: z }), I.pendingPublishPromises.delete(c), yield I.waitForNextEngineRestart(), yield I.publishOrRepublishTrack(c, F, L, !0);
					throw z;
				} finally {
					I.pendingPublishPromises.delete(c);
				}
			}();
		});
	}
	waitUntilEngineConnected() {
		return this.signalConnectedFuture ||= new Future(), this.signalConnectedFuture.promise;
	}
	hasPermissionsToPublish(c) {
		if (!this.permissions) return this.log.warn("no permissions present for publishing track", getLogContextFromTrack(c)), !1;
		let F = this.permissions, I = F.canPublish, L = F.canPublishSources;
		return I && (L.length === 0 || L.map((c) => getTrackSourceFromProto(c)).includes(c.source)) ? !0 : (this.log.warn("insufficient permissions to publish", getLogContextFromTrack(c)), !1);
	}
	publish(c, F, I) {
		return __awaiter(this, void 0, void 0, function* () {
			if (!this.hasPermissionsToPublish(c)) throw new PublishTrackError("failed to publish track, insufficient permissions", 403);
			Array.from(this.trackPublications.values()).find((F) => isLocalTrack(c) && F.source === c.source) && c.source !== Track.Source.Unknown && this.log.info(`publishing a second track with the same source: ${c.source}`, getLogContextFromTrack(c)), F.stopMicTrackOnMute && isAudioTrack(c) && (c.stopOnMute = !0), c.source === Track.Source.ScreenShare && isFireFox() && (F.simulcast = !1), F.videoCodec === "av1" && !supportsAV1() && (F.videoCodec = void 0), F.videoCodec === "vp9" && !supportsVP9() && (F.videoCodec = void 0), F.videoCodec === void 0 && (F.videoCodec = defaultVideoCodec), this.enabledPublishVideoCodecs.length > 0 && (this.enabledPublishVideoCodecs.some((c) => F.videoCodec === mimeTypeToVideoCodecString(c.mime)) || (F.videoCodec = mimeTypeToVideoCodecString(this.enabledPublishVideoCodecs[0].mime)));
			let L = F.videoCodec;
			c.on(TrackEvent.Muted, this.onTrackMuted), c.on(TrackEvent.Unmuted, this.onTrackUnmuted), c.on(TrackEvent.Ended, this.handleTrackEnded), c.on(TrackEvent.UpstreamPaused, this.onTrackUpstreamPaused), c.on(TrackEvent.UpstreamResumed, this.onTrackUpstreamResumed), c.on(TrackEvent.AudioTrackFeatureUpdate, this.onTrackFeatureUpdate);
			let R = [], z = !(F.dtx ?? !0), B = c.getSourceTrackSettings();
			B.autoGainControl && R.push(AudioTrackFeature.TF_AUTO_GAIN_CONTROL), B.echoCancellation && R.push(AudioTrackFeature.TF_ECHO_CANCELLATION), B.noiseSuppression && R.push(AudioTrackFeature.TF_NOISE_SUPPRESSION), B.channelCount && B.channelCount > 1 && R.push(AudioTrackFeature.TF_STEREO), z && R.push(AudioTrackFeature.TF_NO_DTX), isLocalAudioTrack(c) && c.hasPreConnectBuffer && R.push(AudioTrackFeature.TF_PRECONNECT_BUFFER);
			let V = this.normalizeRequestedFrameMetadataOptions(c, F), H = new AddTrackRequest({
				cid: c.mediaStreamTrack.id,
				name: F.name,
				type: Track.kindToProto(c.kind),
				muted: c.isMuted,
				source: Track.sourceToProto(c.source),
				disableDtx: z,
				encryption: this.encryptionType,
				stereo: I,
				disableRed: this.isE2EEEnabled || !(F.red ?? !0),
				stream: F?.stream,
				backupCodecPolicy: F?.backupCodecPolicy,
				audioFeatures: R,
				packetTrailerFeatures: V
			}), U;
			if (c.kind === Track.Kind.Video) {
				let I;
				try {
					I = yield c.waitForDimensions();
				} catch {
					let F = this.roomOptions.videoCaptureDefaults?.resolution ?? VideoPresets.h720.resolution;
					I = {
						width: F.width,
						height: F.height
					}, this.log.error("could not determine track dimensions, using defaults", Object.assign(Object.assign({}, getLogContextFromTrack(c)), { dims: I }));
				}
				if (H.width = I.width, H.height = I.height, isLocalVideoTrack(c)) {
					isSVCSimulcast(L, F) && (usesLegacySVCEncodings() || !isSVCSimulcastSupportedByServer(this.engine?.serverVersion)) && (F.simulcast = !1, this.log.info("SVC simulcast is not supported, disabling simulcast.", getLogContextFromTrack(c)));
					let I = isSVCSimulcast(L, F);
					isSVCCodec(L) && !I && (c.source === Track.Source.ScreenShare && (F.scalabilityMode = "L1T3", "contentHint" in c.mediaStreamTrack && (c.mediaStreamTrack.contentHint = "motion", this.log.debug("forcing contentHint to motion for screenshare with SVC codecs", getLogContextFromTrack(c)))), F.scalabilityMode = F.scalabilityMode ?? "L3T3_KEY");
					let R = new SimulcastCodec({
						codec: L,
						cid: c.mediaStreamTrack.id
					});
					I && (R.videoLayerMode = VideoLayer_Mode.ONE_SPATIAL_LAYER_PER_STREAM), H.simulcastCodecs = [R], F.backupCodec === !0 && (F.backupCodec = { codec: defaultVideoCodec }), F.backupCodec && L !== F.backupCodec.codec && H.encryption === Encryption_Type.NONE && (this.roomOptions.dynacast || (this.roomOptions.dynacast = !0), H.simulcastCodecs.push(new SimulcastCodec({
						codec: F.backupCodec.codec,
						cid: ""
					})));
				}
				U = computeVideoEncodings(c.source === Track.Source.ScreenShare, H.width, H.height, F), H.layers = videoLayersFromEncodings(H.width, H.height, U, isSVCCodec(F.videoCodec) && !isSVCSimulcast(F.videoCodec, F));
			} else c.kind === Track.Kind.Audio && (U = [{
				maxBitrate: F.audioPreset?.maxBitrate,
				priority: F.audioPreset?.priority ?? "high",
				networkPriority: F.audioPreset?.priority ?? "high"
			}]);
			if (!this.engine || this.engine.isClosed) throw new UnexpectedConnectionState("cannot publish track when not connected");
			let W = () => __awaiter(this, void 0, void 0, function* () {
				if (!this.engine.pcManager) throw new UnexpectedConnectionState("pcManager is not ready");
				if (c.sender = yield this.engine.createSender(c, F, U), isLocalVideoTrack(c) && (c.publishOptions = F), this.emit(ParticipantEvent.LocalSenderCreated, c.sender, c), isLocalVideoTrack(c) && (F.degradationPreference ??= getDefaultDegradationPreference(c), c.setDegradationPreference(F.degradationPreference)), U) {
					if (isFireFox() && c.kind === Track.Kind.Audio) {
						let F;
						for (let I of this.engine.pcManager.publisher.getTransceivers()) if (I.sender === c.sender) {
							F = I;
							break;
						}
						F && this.engine.pcManager.publisher.setTrackCodecBitrate({
							transceiver: F,
							codec: "opus",
							maxbr: U[0]?.maxBitrate ? U[0].maxBitrate / 1e3 : 0
						});
					} else if (c.codec && isVideoCodec(c.codec)) {
						let I = computeStartTargetBitrate(c.codec, F, U);
						I > 0 && this.engine.pcManager.publisher.setTrackCodecBitrate({
							cid: H.cid,
							codec: c.codec,
							maxbr: I / 1e3,
							isScreenShare: c.source === Track.Source.ScreenShare
						});
					}
				}
				yield this.engine.negotiate();
			}), G, K = new Promise((F, I) => __awaiter(this, void 0, void 0, function* () {
				try {
					G = yield this.engine.addTrack(H), F(G);
				} catch (F) {
					if (c.sender && this.engine.pcManager?.publisher) {
						try {
							this.engine.pcManager.publisher.removeTrack(c.sender);
						} catch (c) {
							this.log.error(c);
						}
						yield this.engine.negotiate().catch((F) => {
							this.log.error("failed to negotiate after removing track due to failed add track request", Object.assign(Object.assign({}, getLogContextFromTrack(c)), { error: F }));
						});
					}
					I(F);
				}
			}));
			if (this.enabledPublishVideoCodecs.length > 0 && V.length === 0) G = (yield Promise.all([K, W()]))[0];
			else {
				G = yield K;
				let I;
				if (G.codecs.forEach((c) => {
					I === void 0 && (I = c.mimeType);
				}), I && c.kind === Track.Kind.Video) {
					let R = mimeTypeToVideoCodecString(I);
					R !== L && (this.log.debug("falling back to server selected codec", Object.assign(Object.assign({}, getLogContextFromTrack(c)), { codec: R })), F.videoCodec = R, U = computeVideoEncodings(c.source === Track.Source.ScreenShare, H.width, H.height, F));
				}
				yield W();
			}
			let q = new LocalTrackPublication(c.kind, G, c, {
				loggerName: this.roomOptions.loggerName,
				loggerContextCb: () => this.logContext
			});
			if (q.on(TrackEvent.CpuConstrained, (c) => this.onTrackCpuConstrained(c, q)), q.options = F, c.sid = G.sid, isLocalVideoTrack(c) && (c.publishOptions = F, H.width && H.height && (c.lastEncodedDimensions = {
				width: H.width,
				height: H.height
			})), this.log.debug(`publishing ${c.kind} with encodings`, {
				encodings: U,
				trackInfo: G
			}), isLocalVideoTrack(c) ? c.startMonitor(this.engine.client) : isLocalAudioTrack(c) && c.startMonitor(), this.addTrackPublication(q), this.emit(ParticipantEvent.LocalTrackPublished, q), isLocalAudioTrack(c) && G.audioFeatures.includes(AudioTrackFeature.TF_PRECONNECT_BUFFER)) {
				let F = c.getPreConnectBuffer(), I = c.getPreConnectBufferMimeType();
				this.on(ParticipantEvent.LocalTrackSubscribed, (F) => {
					if (F.trackSid === G.sid) {
						if (!c.hasPreConnectBuffer) {
							this.log.warn("subscribe event came to late, buffer already closed");
							return;
						}
						this.log.debug("finished recording preconnect buffer", getLogContextFromTrack(c)), c.stopPreConnectBuffer();
					}
				}), F && new Promise((L, R) => __awaiter(this, void 0, void 0, function* () {
					var z, V, H, U;
					try {
						this.log.debug("waiting for agent", getLogContextFromTrack(c));
						let J = setTimeout(() => {
							R(/* @__PURE__ */ Error("agent not active within 10 seconds"));
						}, 1e4), Y = yield this.waitUntilActiveAgentPresent();
						clearTimeout(J), this.log.debug("sending preconnect buffer", getLogContextFromTrack(c));
						let X = yield this.streamBytes({
							name: "preconnect-buffer",
							mimeType: I,
							topic: "lk.agent.pre-connect-audio-buffer",
							destinationIdentities: [Y.identity],
							attributes: {
								trackId: q.trackSid,
								sampleRate: String(B.sampleRate ?? "48000"),
								channels: String(B.channelCount ?? "1")
							}
						});
						try {
							for (var W = !0, G = __asyncValues(F), K; K = yield G.next(), z = K.done, !z; W = !0) {
								U = K.value, W = !1;
								let c = U;
								yield X.write(c);
							}
						} catch (c) {
							V = { error: c };
						} finally {
							try {
								!W && !z && (H = G.return) && (yield H.call(G));
							} finally {
								if (V) throw V.error;
							}
						}
						yield X.close(), L();
					} catch (c) {
						R(c);
					}
				})).then(() => {
					this.log.debug("preconnect buffer sent successfully", getLogContextFromTrack(c));
				}).catch((F) => {
					this.log.error("error sending preconnect buffer", Object.assign(Object.assign({}, getLogContextFromTrack(c)), { error: F }));
				});
			}
			return q;
		});
	}
	canPublishFrameMetadata() {
		return !!(this.roomOptions.e2ee || this.roomOptions.encryption || isFrameMetadataSupported(this.roomOptions.frameMetadata ?? this.roomOptions.packetTrailer));
	}
	normalizeRequestedFrameMetadataOptions(c, F) {
		let I = F.frameMetadata ?? F.packetTrailer;
		if (c.kind !== Track.Kind.Video || !hasFrameMetadataPublishOptions(I)) return F.frameMetadata = void 0, F.packetTrailer = void 0, [];
		if (!this.canPublishFrameMetadata()) return this.log.warn("frame metadata transform not supported; not advertising features", Object.assign(Object.assign({}, this.logContext), getLogContextFromTrack(c))), F.frameMetadata = void 0, F.packetTrailer = void 0, [];
		let L = getFrameMetadataFeatures(I), R = getFrameMetadataPublishOptions(L);
		return F.frameMetadata = R, F.packetTrailer = R, L;
	}
	get isLocal() {
		return !0;
	}
	publishAdditionalCodecForTrack(c, F, I) {
		return __awaiter(this, void 0, void 0, function* () {
			if (this.encryptionType !== Encryption_Type.NONE) return;
			let L;
			if (this.trackPublications.forEach((F) => {
				F.track && F.track === c && (L = F);
			}), !L) throw new TrackInvalidError("track is not published");
			if (!isLocalVideoTrack(c)) throw new TrackInvalidError("track is not a video track");
			let R = Object.assign(Object.assign({}, this.roomOptions?.publishDefaults), I), z = computeTrackBackupEncodings(c, F, R);
			if (!z) {
				this.log.info("backup codec has been disabled, ignoring request to add additional codec for track", getLogContextFromTrack(c));
				return;
			}
			let B = c.addSimulcastTrack(F, z);
			if (!B) return;
			let V = this.normalizeRequestedFrameMetadataOptions(c, R), H = new AddTrackRequest({
				cid: B.mediaStreamTrack.id,
				type: Track.kindToProto(c.kind),
				muted: c.isMuted,
				source: Track.sourceToProto(c.source),
				sid: c.sid,
				packetTrailerFeatures: V,
				simulcastCodecs: [{
					codec: R.videoCodec,
					cid: B.mediaStreamTrack.id
				}]
			});
			if (H.layers = videoLayersFromEncodings(H.width, H.height, z), !this.engine || this.engine.isClosed) throw new UnexpectedConnectionState("cannot publish track when not connected");
			let U = (yield Promise.all([this.engine.addTrack(H), (() => __awaiter(this, void 0, void 0, function* () {
				yield this.engine.createSimulcastSender(c, B, R, z), yield this.engine.negotiate();
			}))()]))[0];
			this.log.debug(`published ${F} for track ${c.sid}`, {
				encodings: z,
				trackInfo: U
			});
		});
	}
	unpublishTrack(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			if (isLocalTrack(c)) {
				let F = this.pendingPublishPromises.get(c);
				F && (this.log.debug("awaiting publish promise before attempting to unpublish", getLogContextFromTrack(c)), yield F);
			}
			let I = this.getPublicationForTrack(c), L = I ? getLogContextFromTrack(I) : void 0;
			if (this.log.info("unpublishing track", L), !I || !I.track) {
				this.log.warn("track was not unpublished because no publication was found", L);
				return;
			}
			c = I.track, c.off(TrackEvent.Muted, this.onTrackMuted), c.off(TrackEvent.Unmuted, this.onTrackUnmuted), c.off(TrackEvent.Ended, this.handleTrackEnded), c.off(TrackEvent.UpstreamPaused, this.onTrackUpstreamPaused), c.off(TrackEvent.UpstreamResumed, this.onTrackUpstreamResumed), c.off(TrackEvent.AudioTrackFeatureUpdate, this.onTrackFeatureUpdate), F === void 0 && (F = this.roomOptions?.stopLocalTrackOnUnpublish ?? !0), F ? c.stop() : c.stopMonitor();
			let R = !1, z = c.sender;
			if (c.sender = void 0, this.engine.pcManager && this.engine.pcManager.currentState < PCTransportState.FAILED && z) try {
				for (let c of this.engine.pcManager.publisher.getTransceivers()) c.sender === z && (c.direction = "inactive", R = !0);
				try {
					R = this.engine.removeTrack(z);
				} catch (c) {
					this.log.warn(c), R = !0;
				}
				if (isLocalVideoTrack(c)) {
					for (let F of c.simulcastCodecs) {
						let c = _slicedToArray(F, 2)[1];
						if (c.sender) {
							try {
								R = this.engine.removeTrack(c.sender);
							} catch (c) {
								this.log.warn(c), R = !0;
							}
							c.sender = void 0;
						}
					}
					c.simulcastCodecs.clear();
				}
			} catch (c) {
				this.log.warn("failed to unpublish track", Object.assign(Object.assign({}, L), { error: c }));
			}
			switch (this.trackPublications.delete(I.trackSid), I.kind) {
				case Track.Kind.Audio:
					this.audioTrackPublications.delete(I.trackSid);
					break;
				case Track.Kind.Video:
					this.videoTrackPublications.delete(I.trackSid);
					break;
			}
			return this.emit(ParticipantEvent.LocalTrackUnpublished, I), I.setTrack(void 0), R && (yield this.engine.negotiate()), I;
		});
	}
	unpublishTracks(c) {
		return __awaiter(this, void 0, void 0, function* () {
			return (yield Promise.all(c.map((c) => this.unpublishTrack(c)))).filter((c) => !!c);
		});
	}
	republishAllTracks(c) {
		return __awaiter(this, arguments, void 0, function(c) {
			var F = this;
			let I = arguments.length > 1 && arguments[1] !== void 0 ? arguments[1] : !0;
			return function* () {
				F.republishPromise && (yield F.republishPromise), F.republishPromise = new TypedPromise((L, R) => __awaiter(F, void 0, void 0, function* () {
					try {
						let F = [];
						this.trackPublications.forEach((I) => {
							I.track && (c && (I.options = Object.assign(Object.assign({}, I.options), c)), F.push(I));
						}), yield Promise.all(F.map((c) => __awaiter(this, void 0, void 0, function* () {
							let F = c.track;
							yield this.unpublishTrack(F, !1), I && !F.isMuted && F.source !== Track.Source.ScreenShare && F.source !== Track.Source.ScreenShareAudio && (isLocalAudioTrack(F) || isLocalVideoTrack(F)) && !F.isUserProvided && (this.log.debug("restarting existing track", { track: c.trackSid }), yield F.restartTrack()), yield this.publishOrRepublishTrack(F, c.options, !0);
						}))), L();
					} catch (c) {
						c instanceof Error ? R(c) : R(Error(String(c)));
					} finally {
						this.republishPromise = void 0;
					}
				})), yield F.republishPromise;
			}();
		});
	}
	publishData(c) {
		return __awaiter(this, arguments, void 0, function(c) {
			var F = this;
			let I = arguments.length > 1 && arguments[1] !== void 0 ? arguments[1] : {};
			return function* () {
				let L = I.reliable ? DataChannelKind.RELIABLE : DataChannelKind.LOSSY, R = I.reliable ? DataPacket_Kind.RELIABLE : DataPacket_Kind.LOSSY, z = I.destinationIdentities, B = I.topic, V = new DataPacket({
					kind: R,
					value: {
						case: "user",
						value: new UserPacket({
							participantIdentity: F.identity,
							payload: c,
							destinationIdentities: z,
							topic: B
						})
					}
				});
				yield F.engine.sendDataPacket(V, L);
			}();
		});
	}
	publishDtmf(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			let I = new DataPacket({
				kind: DataPacket_Kind.RELIABLE,
				value: {
					case: "sipDtmf",
					value: new SipDTMF({
						code: c,
						digit: F
					})
				}
			});
			yield this.engine.sendDataPacket(I, DataChannelKind.RELIABLE);
		});
	}
	sendChatMessage(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			let I = {
				id: crypto.randomUUID(),
				message: c,
				timestamp: Date.now(),
				attachedFiles: F?.attachments
			}, L = new DataPacket({ value: {
				case: "chatMessage",
				value: new ChatMessage(Object.assign(Object.assign({}, I), { timestamp: protoInt64.parse(I.timestamp) }))
			} });
			return yield this.engine.sendDataPacket(L, DataChannelKind.RELIABLE), this.emit(ParticipantEvent.ChatMessage, I), I;
		});
	}
	editChatMessage(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			let I = Object.assign(Object.assign({}, F), {
				message: c,
				editTimestamp: Date.now()
			}), L = new DataPacket({ value: {
				case: "chatMessage",
				value: new ChatMessage(Object.assign(Object.assign({}, I), {
					timestamp: protoInt64.parse(I.timestamp),
					editTimestamp: protoInt64.parse(I.editTimestamp)
				}))
			} });
			return yield this.engine.sendDataPacket(L, DataChannelKind.RELIABLE), this.emit(ParticipantEvent.ChatMessage, I), I;
		});
	}
	sendText(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			return this.roomOutgoingDataStreamManager.sendText(c, F);
		});
	}
	streamText(c) {
		return __awaiter(this, void 0, void 0, function* () {
			return this.roomOutgoingDataStreamManager.streamText(c);
		});
	}
	sendFile(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			return this.roomOutgoingDataStreamManager.sendFile(c, F);
		});
	}
	sendBytes(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			return this.roomOutgoingDataStreamManager.sendBytes(c, F);
		});
	}
	streamBytes(c) {
		return __awaiter(this, void 0, void 0, function* () {
			return this.roomOutgoingDataStreamManager.streamBytes(c);
		});
	}
	performRpc(c) {
		return this.rpcClientManager.performRpc(c).then((c) => {
			let F = _slicedToArray(c, 2);
			return F[0], F[1];
		});
	}
	registerRpcMethod(c, F) {
		this.rpcServerManager.registerRpcMethod(c, F);
	}
	unregisterRpcMethod(c) {
		this.rpcServerManager.unregisterRpcMethod(c);
	}
	setTrackSubscriptionPermissions(c) {
		this.participantTrackPermissions = arguments.length > 1 && arguments[1] !== void 0 ? arguments[1] : [], this.allParticipantsAllowedToSubscribe = c, this.engine.client.isDisconnected || this.updateTrackSubscriptionPermissions();
	}
	setEnabledPublishCodecs(c) {
		this.enabledPublishVideoCodecs = c.filter((c) => c.mime.split("/")[0].toLowerCase() === "video");
	}
	updateInfo(c) {
		return super.updateInfo(c) ? (c.tracks.forEach((c) => {
			let F = this.trackPublications.get(c.sid);
			if (F) {
				let I = F.isMuted || (F.track?.isUpstreamPaused ?? !1);
				I !== c.muted && (this.log.debug("updating server mute state after reconcile", Object.assign(Object.assign({}, getLogContextFromTrack(F)), { mutedOnServer: I })), this.engine.client.sendMuteTrack(c.sid, I));
			}
		}), !0) : !1;
	}
	setActiveAgent(c) {
		var F, I, L, R;
		this.firstActiveAgent = c, c && !this.firstActiveAgent && (this.firstActiveAgent = c), c ? (I = (F = this.activeAgentFuture)?.resolve) == null || I.call(F, c) : (R = (L = this.activeAgentFuture)?.reject) == null || R.call(L, /* @__PURE__ */ Error("Agent disconnected")), this.activeAgentFuture = void 0;
	}
	waitUntilActiveAgentPresent() {
		return this.firstActiveAgent ? Promise.resolve(this.firstActiveAgent) : (this.activeAgentFuture ||= new Future(), this.activeAgentFuture.promise);
	}
	getPublicationForTrack(c) {
		let F;
		return this.trackPublications.forEach((I) => {
			let L = I.track;
			L && (c instanceof MediaStreamTrack ? (isLocalAudioTrack(L) || isLocalVideoTrack(L)) && L.mediaStreamTrack === c && (F = I) : c === L && (F = I));
		}), F;
	}
	waitForPendingPublicationOfSource(c) {
		return __awaiter(this, void 0, void 0, function* () {
			let F = Date.now();
			for (; Date.now() < F + 1e4;) {
				let F = Array.from(this.pendingPublishPromises.entries()).find((F) => _slicedToArray(F, 1)[0].source === c);
				if (F) return F[1];
				yield sleep(20);
			}
		});
	}
	publishDataTrack(c) {
		return __awaiter(this, void 0, void 0, function* () {
			let F = new LocalDataTrack(c, this.roomOutgoingDataTrackManager);
			return yield F.publish(), F;
		});
	}
}, DeferrableMapAbortError = class extends DOMException {
	constructor(c, F) {
		super(c, "AbortError"), this.reason = F;
	}
}, DeferrableMap = class extends Map {
	constructor() {
		super(...arguments), this.pending = /* @__PURE__ */ new Map();
	}
	set(c, F) {
		var I;
		super.set(c, F);
		let L = this.pending?.get(c);
		if (L) {
			for (let c of L) c.isResolved || (I = c.resolve) == null || I.call(c, F);
			this.pending.delete(c);
		}
		return this;
	}
	get [Symbol.toStringTag]() {
		return "DeferrableMap";
	}
	getDeferred(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			let I = this.get(c);
			if (I !== void 0) return I;
			if (F?.aborted) throw new DeferrableMapAbortError("The operation was aborted.", F.reason);
			let L = new Future(void 0, () => {
				let F = this.pending.get(c);
				if (!F) return;
				let I = F.indexOf(L);
				I !== -1 && F.splice(I, 1), F.length === 0 && this.pending.delete(c);
			}), R = this.pending.get(c);
			if (R ? R.push(L) : this.pending.set(c, [L]), F) {
				let c = () => {
					var c;
					L.isResolved || (c = L.reject) == null || c.call(L, new DeferrableMapAbortError("The operation was aborted.", F.reason));
				};
				F.addEventListener("abort", c, { once: !0 }), L.promise.finally(() => {
					F.removeEventListener("abort", c);
				});
			}
			return L.promise;
		});
	}
}, RemoteTrackPublication = class extends TrackPublication {
	constructor(c, F, I, L) {
		super(c, F.sid, F.name, L), this.track = void 0, this.allowed = !0, this.requestedDisabled = void 0, this.visible = !0, this.handleEnded = (c) => {
			this.setTrack(void 0), this.emit(TrackEvent.Ended, c);
		}, this.handleVisibilityChange = (c) => {
			this.log.debug(`adaptivestream video visibility ${this.trackSid}, visible=${c}`, this.logContext), this.visible = c, this.emitTrackUpdate();
		}, this.handleVideoDimensionsChange = (c) => {
			this.log.debug(`adaptivestream video dimensions ${c.width}x${c.height}`, this.logContext), this.videoDimensionsAdaptiveStream = c, this.emitTrackUpdate();
		}, this.subscribed = I, this.updateInfo(F);
	}
	setSubscribed(c) {
		let F = this.subscriptionStatus, I = this.permissionStatus;
		this.subscribed = c, c && (this.allowed = !0);
		let L = new UpdateSubscription({
			trackSids: [this.trackSid],
			subscribe: this.subscribed,
			participantTracks: [new ParticipantTracks({
				participantSid: "",
				trackSids: [this.trackSid]
			})]
		});
		this.emit(TrackEvent.UpdateSubscription, L), this.emitSubscriptionUpdateIfChanged(F), this.emitPermissionUpdateIfChanged(I);
	}
	get subscriptionStatus() {
		return this.subscribed === !1 ? TrackPublication.SubscriptionStatus.Unsubscribed : super.isSubscribed ? TrackPublication.SubscriptionStatus.Subscribed : TrackPublication.SubscriptionStatus.Desired;
	}
	get permissionStatus() {
		return this.allowed ? TrackPublication.PermissionStatus.Allowed : TrackPublication.PermissionStatus.NotAllowed;
	}
	get isSubscribed() {
		return this.subscribed === !1 ? !1 : super.isSubscribed;
	}
	get isDesired() {
		return this.subscribed !== !1;
	}
	get isEnabled() {
		return this.requestedDisabled === void 0 ? this.isAdaptiveStream ? this.visible : !0 : !this.requestedDisabled;
	}
	get isLocal() {
		return !1;
	}
	setEnabled(c) {
		!this.isManualOperationAllowed() || this.requestedDisabled === !c || (this.requestedDisabled = !c, this.emitTrackUpdate());
	}
	setVideoQuality(c) {
		!this.isManualOperationAllowed() || this.requestedMaxQuality === c || (this.requestedMaxQuality = c, this.requestedVideoDimensions = void 0, this.emitTrackUpdate());
	}
	setVideoDimensions(c) {
		this.isManualOperationAllowed() && (this.requestedVideoDimensions?.width === c.width && this.requestedVideoDimensions?.height === c.height || (isRemoteVideoTrack(this.track) && (this.requestedVideoDimensions = c), this.requestedMaxQuality = void 0, this.emitTrackUpdate()));
	}
	setVideoFPS(c) {
		this.isManualOperationAllowed() && isRemoteVideoTrack(this.track) && this.fps !== c && (this.fps = c, this.emitTrackUpdate());
	}
	get videoQuality() {
		return this.requestedMaxQuality ?? VideoQuality.HIGH;
	}
	setTrack(c) {
		let F = this.subscriptionStatus, I = this.permissionStatus, L = this.track;
		L !== c && (L && (L.off(TrackEvent.VideoDimensionsChanged, this.handleVideoDimensionsChange), L.off(TrackEvent.VisibilityChanged, this.handleVisibilityChange), L.off(TrackEvent.Ended, this.handleEnded), L.detach(), L.stopMonitor(), this.emit(TrackEvent.Unsubscribed, L)), super.setTrack(c), c && (c.sid = this.trackSid, c.on(TrackEvent.VideoDimensionsChanged, this.handleVideoDimensionsChange), c.on(TrackEvent.VisibilityChanged, this.handleVisibilityChange), c.on(TrackEvent.Ended, this.handleEnded), this.emit(TrackEvent.Subscribed, c)), this.emitPermissionUpdateIfChanged(I), this.emitSubscriptionUpdateIfChanged(F));
	}
	setAllowed(c) {
		let F = this.subscriptionStatus, I = this.permissionStatus;
		this.allowed = c, this.emitPermissionUpdateIfChanged(I), this.emitSubscriptionUpdateIfChanged(F);
	}
	setSubscriptionError(c) {
		this.emit(TrackEvent.SubscriptionFailed, c);
	}
	updateInfo(c) {
		super.updateInfo(c);
		let F = this.metadataMuted;
		this.metadataMuted = c.muted, this.track ? this.track.setMuted(c.muted) : F !== c.muted && this.emit(c.muted ? TrackEvent.Muted : TrackEvent.Unmuted);
	}
	emitSubscriptionUpdateIfChanged(c) {
		let F = this.subscriptionStatus;
		c !== F && this.emit(TrackEvent.SubscriptionStatusChanged, F, c);
	}
	emitPermissionUpdateIfChanged(c) {
		this.permissionStatus !== c && this.emit(TrackEvent.SubscriptionPermissionChanged, this.permissionStatus, c);
	}
	isManualOperationAllowed() {
		return this.isDesired ? !0 : (this.log.warn("cannot update track settings when not subscribed", this.logContext), !1);
	}
	get isAdaptiveStream() {
		return isRemoteVideoTrack(this.track) && this.track.isAdaptiveStream;
	}
	emitTrackUpdate() {
		let c = new UpdateTrackSettings({
			trackSids: [this.trackSid],
			disabled: !this.isEnabled,
			fps: this.fps
		});
		if (this.kind === Track.Kind.Video) {
			let F = this.requestedVideoDimensions;
			if (this.videoDimensionsAdaptiveStream !== void 0) if (F) areDimensionsSmaller(this.videoDimensionsAdaptiveStream, F) && (this.log.debug("using adaptive stream dimensions instead of requested", Object.assign(Object.assign({}, this.logContext), this.videoDimensionsAdaptiveStream)), F = this.videoDimensionsAdaptiveStream);
			else if (this.requestedMaxQuality !== void 0 && this.trackInfo) {
				let c = layerDimensionsFor(this.trackInfo, this.requestedMaxQuality);
				c && areDimensionsSmaller(this.videoDimensionsAdaptiveStream, c) && (this.log.debug("using adaptive stream dimensions instead of max quality layer", Object.assign(Object.assign({}, this.logContext), this.videoDimensionsAdaptiveStream)), F = this.videoDimensionsAdaptiveStream);
			} else this.log.debug("using adaptive stream dimensions", Object.assign(Object.assign({}, this.logContext), this.videoDimensionsAdaptiveStream)), F = this.videoDimensionsAdaptiveStream;
			F ? (c.width = Math.ceil(F.width), c.height = Math.ceil(F.height)) : this.requestedMaxQuality === void 0 ? (this.log.debug("using default quality", Object.assign(Object.assign({}, this.logContext), { quality: VideoQuality.HIGH })), c.quality = VideoQuality.HIGH) : (this.log.debug("using requested max quality", Object.assign(Object.assign({}, this.logContext), { quality: this.requestedMaxQuality })), c.quality = this.requestedMaxQuality);
		}
		this.emit(TrackEvent.UpdateSettings, c);
	}
}, RemoteParticipant = class c extends Participant {
	static fromParticipantInfo(F, I, L, R) {
		return new c(F, I.sid, I.identity, I.name, I.metadata, I.attributes, L, I.kind, I.dataTracks.map((c) => new RemoteDataTrack(DataTrackInfo.from(c), R, { publisherIdentity: I.identity })), I.clientProtocol, I.capabilities);
	}
	get logContext() {
		return Object.assign(Object.assign({}, super.logContext), {
			remoteParticipantID: this.sid,
			remoteParticipant: this.identity
		});
	}
	constructor(c, F, I, L, R, z, B) {
		let V = arguments.length > 7 && arguments[7] !== void 0 ? arguments[7] : ParticipantInfo_Kind.STANDARD, H = arguments.length > 8 && arguments[8] !== void 0 ? arguments[8] : [], U = arguments.length > 9 && arguments[9] !== void 0 ? arguments[9] : 0, W = arguments.length > 10 && arguments[10] !== void 0 ? arguments[10] : [];
		super(F, I || "", L, R, z, B, V), this.signalClient = c, this.trackPublications = /* @__PURE__ */ new Map(), this.audioTrackPublications = /* @__PURE__ */ new Map(), this.videoTrackPublications = /* @__PURE__ */ new Map(), this.dataTracks = new DeferrableMap(H.map((c) => [c.info.name, c])), this.volumeMap = /* @__PURE__ */ new Map(), this.clientProtocol = U, this.capabilities = W;
	}
	addTrackPublication(c) {
		super.addTrackPublication(c), c.on(TrackEvent.UpdateSettings, (F) => {
			this.log.debug("send update settings", Object.assign(Object.assign(Object.assign({}, this.logContext), getLogContextFromTrack(c)), { settings: F })), this.signalClient.sendUpdateTrackSettings(F);
		}), c.on(TrackEvent.UpdateSubscription, (c) => {
			c.participantTracks.forEach((c) => {
				c.participantSid = this.sid;
			}), this.signalClient.sendUpdateSubscription(c);
		}), c.on(TrackEvent.SubscriptionPermissionChanged, (F) => {
			this.emit(ParticipantEvent.TrackSubscriptionPermissionChanged, c, F);
		}), c.on(TrackEvent.SubscriptionStatusChanged, (F) => {
			this.emit(ParticipantEvent.TrackSubscriptionStatusChanged, c, F);
		}), c.on(TrackEvent.Subscribed, (F) => {
			this.emit(ParticipantEvent.TrackSubscribed, F, c);
		}), c.on(TrackEvent.Unsubscribed, (F) => {
			this.emit(ParticipantEvent.TrackUnsubscribed, F, c);
		}), c.on(TrackEvent.SubscriptionFailed, (F) => {
			this.emit(ParticipantEvent.TrackSubscriptionFailed, c.trackSid, F);
		});
	}
	getTrackPublication(c) {
		let F = super.getTrackPublication(c);
		if (F) return F;
	}
	getTrackPublicationByName(c) {
		let F = super.getTrackPublicationByName(c);
		if (F) return F;
	}
	setVolume(c) {
		let F = arguments.length > 1 && arguments[1] !== void 0 ? arguments[1] : Track.Source.Microphone;
		this.volumeMap.set(F, c);
		let I = this.getTrackPublication(F);
		I && I.track && I.track.setVolume(c);
	}
	getVolume() {
		let c = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : Track.Source.Microphone, F = this.getTrackPublication(c);
		return F && F.track ? F.track.getVolume() : this.volumeMap.get(c);
	}
	addSubscribedMediaTrack(c, F, I, L, R, z) {
		let B = this.getTrackPublicationBySid(F);
		if (B || F.startsWith("TR") || this.trackPublications.forEach((F) => {
			!B && c.kind === F.kind.toString() && (B = F);
		}), !B) {
			if (z === 0) {
				this.log.error("could not find published track", Object.assign(Object.assign({}, this.logContext), { trackSid: F })), this.emit(ParticipantEvent.TrackSubscriptionFailed, F);
				return;
			}
			z === void 0 && (z = 20), setTimeout(() => {
				this.addSubscribedMediaTrack(c, F, I, L, R, z - 1);
			}, 150);
			return;
		}
		if (c.readyState === "ended") {
			this.log.error("unable to subscribe because MediaStreamTrack is ended. Do not call MediaStreamTrack.stop()", Object.assign(Object.assign({}, this.logContext), getLogContextFromTrack(B))), this.emit(ParticipantEvent.TrackSubscriptionFailed, F);
			return;
		}
		let V = c.kind === "video", H;
		return H = V ? new RemoteVideoTrack(c, F, L, R) : new RemoteAudioTrack(c, F, L, this.audioContext, this.audioOutput), H.source = B.source, H.isMuted = B.isMuted, H.setMediaStream(I), H.start(), B.setTrack(H), this.volumeMap.has(B.source) && isRemoteTrack(H) && isAudioTrack(H) && H.setVolume(this.volumeMap.get(B.source)), B;
	}
	get hasMetadata() {
		return !!this.participantInfo;
	}
	getTrackPublicationBySid(c) {
		return this.trackPublications.get(c);
	}
	updateInfo(c) {
		if (!super.updateInfo(c)) return !1;
		let F = /* @__PURE__ */ new Map(), I = /* @__PURE__ */ new Map();
		return c.tracks.forEach((c) => {
			let L = this.getTrackPublicationBySid(c.sid);
			if (L) L.updateInfo(c);
			else {
				let F = Track.kindFromProto(c.type);
				if (!F) return;
				L = new RemoteTrackPublication(F, c, this.signalClient.connectOptions?.autoSubscribe, {
					loggerContextCb: () => this.logContext,
					loggerName: this.loggerOptions?.loggerName
				}), L.updateInfo(c), I.set(c.sid, L);
				let R = Array.from(this.trackPublications.values()).find((c) => c.source === L?.source);
				R && L.source !== Track.Source.Unknown && this.log.debug(`received a second track publication for ${this.identity} with the same source: ${L.source}`, Object.assign(Object.assign({}, this.logContext), {
					oldTrack: getLogContextFromTrack(R),
					newTrack: getLogContextFromTrack(L)
				})), this.addTrackPublication(L);
			}
			F.set(c.sid, L);
		}), this.trackPublications.forEach((c) => {
			F.has(c.trackSid) || (this.log.trace("detected removed track on remote participant, unpublishing", Object.assign(Object.assign({}, this.logContext), getLogContextFromTrack(c))), this.unpublishTrack(c.trackSid, !0));
		}), I.forEach((c) => {
			this.emit(ParticipantEvent.TrackPublished, c);
		}), !0;
	}
	unpublishTrack(c, F) {
		let I = this.trackPublications.get(c);
		if (!I) return;
		let L = I.track;
		switch (L && (L.stop(), I.setTrack(void 0)), this.trackPublications.delete(c), I.kind) {
			case Track.Kind.Audio:
				this.audioTrackPublications.delete(c);
				break;
			case Track.Kind.Video:
				this.videoTrackPublications.delete(c);
				break;
		}
		F && this.emit(ParticipantEvent.TrackUnpublished, I);
	}
	setAudioOutput(c) {
		return __awaiter(this, void 0, void 0, function* () {
			this.audioOutput = c;
			let F = [];
			this.audioTrackPublications.forEach((I) => {
				isAudioTrack(I.track) && isRemoteTrack(I.track) && F.push(I.track.setSinkId(c.deviceId ?? "default"));
			}), yield Promise.all(F);
		});
	}
	addRemoteDataTrack(c) {
		this.dataTracks.set(c.info.name, c);
	}
	removeRemoteDataTrack(c) {
		for (let I of this.dataTracks.entries()) {
			var F = _slicedToArray(I, 2);
			let L = F[0];
			c === F[1].info.sid && this.dataTracks.delete(L);
		}
	}
	emit(c) {
		var F = [...arguments].slice(1);
		return this.log.trace("participant event", Object.assign(Object.assign({}, this.logContext), {
			event: c,
			args: F
		})), super.emit(c, ...F);
	}
}, ConnectionState;
(function(c) {
	c.Disconnected = "disconnected", c.Connecting = "connecting", c.Connected = "connected", c.Reconnecting = "reconnecting", c.SignalReconnecting = "signalReconnecting";
})(ConnectionState ||= {});
var CONNECTION_RECONCILE_FREQUENCY_MS = 4 * 1e3, STATS_LOG_FREQUENCY_MS = 30 * 1e3, Room = class c extends eventsExports.EventEmitter {
	get hasE2EESetup() {
		return this.e2eeManager !== void 0;
	}
	constructor(F) {
		var I, L, z;
		if (super(), I = this, this.state = ConnectionState.Disconnected, this.activeSpeakers = [], this.isE2EEEnabled = !1, this.audioEnabled = !0, this.e2eeStateMutex = new _(), this.isVideoPlaybackBlocked = !1, this.log = livekitLogger, this.statsLog = livekitLogger, this.bufferedEvents = [], this.isResuming = !1, this.pendingTrackAddedCallbacks = /* @__PURE__ */ new Map(), this.connect = (c, F, I) => __awaiter(this, void 0, void 0, function* () {
			if (!isBrowserSupported()) throw isReactNative() ? Error("WebRTC isn't detected, have you called registerGlobals?") : Error("LiveKit doesn't seem to be supported on this browser. Try to update your browser and make sure no browser extensions are disabling webRTC.");
			let L = yield this.disconnectLock.lock();
			if (this.state === ConnectionState.Connected) return this.log.info(`already connected to room ${this.name}`), L(), Promise.resolve();
			if (this.connectFuture) return L(), this.connectFuture.promise;
			this.setAndEmitConnectionState(ConnectionState.Connecting), this.regionUrlProvider?.getServerUrl().toString() !== ensureTrailingSlash(c) && (this.regionUrl = void 0, this.regionUrlProvider = void 0), isCloud(new URL(c)) && (this.regionUrlProvider === void 0 ? this.regionUrlProvider = new RegionUrlProvider(c, F) : this.regionUrlProvider.updateToken(F), this.regionUrlProvider.fetchRegionSettings().then((c) => {
				var F;
				(F = this.regionUrlProvider) == null || F.setServerReportedRegions(c);
			}).catch((c) => {
				this.log.warn("could not fetch region settings", { error: c });
			}));
			let R = (z, B, V) => __awaiter(this, void 0, void 0, function* () {
				this.abortController && this.abortController.abort();
				let H = new AbortController();
				this.abortController = H, L?.();
				try {
					if (yield BackOffStrategy.getInstance().getBackOffPromise(c), H.signal.aborted) throw ConnectionError.cancelled("Connection attempt aborted");
					yield this.attemptConnection(V ?? c, F, I, H), this.abortController = void 0, z();
				} catch (F) {
					if (this.regionUrlProvider && F instanceof ConnectionError && canFailOverToAnotherRegion(F)) {
						let I = null;
						try {
							this.log.debug("Fetching next region"), I = yield this.regionUrlProvider.getNextBestRegionUrl(this.abortController?.signal);
						} catch (c) {
							if (c instanceof ConnectionError && (c.status === 401 || c.reason === ConnectionErrorReason.Cancelled)) {
								this.handleDisconnect(this.options.stopLocalTrackOnUnpublish), B(c);
								return;
							}
						}
						[
							ConnectionErrorReason.InternalError,
							ConnectionErrorReason.ServerUnreachable,
							ConnectionErrorReason.Timeout
						].includes(F.reason) && (this.log.debug("Adding failed connection attempt to back off"), BackOffStrategy.getInstance().addFailedConnectionAttempt(c)), I && !this.abortController?.signal.aborted ? (this.log.info(`Initial connection failed with ConnectionError: ${F.message}. Retrying with another region: ${I}`), this.recreateEngine(!0), yield R(z, B, I)) : (this.handleDisconnect(this.options.stopLocalTrackOnUnpublish, getDisconnectReasonFromConnectionError(F)), B(F));
					} else {
						let c = DisconnectReason.UNKNOWN_REASON;
						F instanceof ConnectionError && (c = getDisconnectReasonFromConnectionError(F)), this.handleDisconnect(this.options.stopLocalTrackOnUnpublish, c), B(F);
					}
				}
			}), z = this.regionUrl;
			return this.regionUrl = void 0, this.connectFuture = new Future((c, F) => {
				R(c, F, z);
			}, () => {
				this.clearConnectionFutures();
			}), this.connectFuture.promise;
		}), this.connectSignal = (c, F, I, L, R, z) => __awaiter(this, void 0, void 0, function* () {
			let B = yield I.join(c, F, {
				autoSubscribe: L.autoSubscribe,
				adaptiveStream: typeof R.adaptiveStream == "object" ? !0 : R.adaptiveStream,
				disableIceLite: L.disableIceLite,
				subscriberAllowPause: L.subscriberAllowPause,
				clientInfoCapabilities: this.getClientInfoCapabilities(R),
				maxRetries: L.maxRetries,
				e2eeEnabled: !!this.e2eeManager,
				websocketTimeout: L.websocketTimeout
			}, z.signal, !R.singlePeerConnection), V = B.joinResponse, H = B.serverInfo;
			if (this.serverInfo = H, !H.version) throw new UnsupportedServer("unknown server version");
			return H.version === "0.15.1" && this.options.dynacast && (this.log.debug("disabling dynacast due to server version"), R.dynacast = !1), V;
		}), this.applyJoinResponse = (c) => {
			let F = c.participant;
			if (this.localParticipant.sid = F.sid, this.localParticipant.identity = F.identity, this.localParticipant.setEnabledPublishCodecs(c.enabledPublishCodecs), this.e2eeManager) try {
				this.e2eeManager.setSifTrailer(c.sifTrailer);
			} catch (c) {
				this.log.error(c instanceof Error ? c.message : "Could not set SifTrailer", { error: c });
			}
			this.handleParticipantUpdates([F, ...c.otherParticipants]), c.room && this.handleRoomUpdate(c.room);
		}, this.attemptConnection = (c, F, I, L) => __awaiter(this, void 0, void 0, function* () {
			this.state === ConnectionState.Reconnecting || this.isResuming || this.engine?.pendingReconnect ? (this.log.info("Reconnection attempt replaced by new connection attempt"), this.recreateEngine(!0)) : this.maybeCreateEngine(), this.regionUrlProvider?.isCloud() && this.engine.setRegionStrategy(this.createRegionStrategy()), this.acquireAudioContext(), this.connOptions = Object.assign(Object.assign({}, roomConnectOptionDefaults), I), this.connOptions.rtcConfig && (this.engine.rtcConfig = this.connOptions.rtcConfig), this.connOptions.peerConnectionTimeout && (this.engine.peerConnectionTimeout = this.connOptions.peerConnectionTimeout);
			try {
				let I = yield this.connectSignal(c, F, this.engine, this.connOptions, this.options, L);
				this.applyJoinResponse(I), this.setupLocalParticipantEvents(), this.emit(RoomEvent.SignalConnected);
			} catch (c) {
				yield this.engine.close(), this.recreateEngine();
				let F = L.signal.aborted ? ConnectionError.cancelled("Signal connection aborted") : ConnectionError.serverUnreachable("could not establish signal connection");
				throw c instanceof Error && (F.message = `${F.message}: ${c.message}`), c instanceof ConnectionError && (F.reason = c.reason, F.status = c.status), this.log.debug("error trying to establish signal connection", { error: c }), F;
			}
			if (L.signal.aborted) throw yield this.engine.close(), this.recreateEngine(), ConnectionError.cancelled("Connection attempt aborted");
			try {
				yield this.engine.waitForPCInitialConnection(this.connOptions.peerConnectionTimeout, L);
			} catch (c) {
				throw yield this.engine.close(), this.recreateEngine(), c;
			}
			isWeb() && this.options.disconnectOnPageLeave && (window.addEventListener("pagehide", this.onPageLeave), window.addEventListener("beforeunload", this.onPageLeave)), isWeb() && window.addEventListener("freeze", this.onPageLeave), this.setAndEmitConnectionState(ConnectionState.Connected), this.emit(RoomEvent.Connected), BackOffStrategy.getInstance().resetFailedConnectionAttempts(c), this.registerConnectionReconcile(), this.regionUrlProvider && this.regionUrlProvider.notifyConnected();
		}), this.disconnect = function() {
			return __awaiter(I, [...[...arguments]], void 0, function() {
				var c = this;
				let F = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : !0;
				return function* () {
					var I, L, R;
					let z = yield c.disconnectLock.lock();
					try {
						if (c.state === ConnectionState.Disconnected) {
							c.log.debug("already disconnected");
							return;
						}
						if (c.log.info("disconnect from room"), c.state === ConnectionState.Connecting || c.state === ConnectionState.Reconnecting || c.isResuming) {
							let F = "Abort connection attempt due to user initiated disconnect";
							c.log.warn(F), (I = c.abortController) == null || I.abort(F), (R = (L = c.connectFuture)?.reject) == null || R.call(L, ConnectionError.cancelled("Client initiated disconnect")), c.connectFuture = void 0;
						}
						c.engine && (c.engine.client.isDisconnected || (yield c.engine.client.sendLeave()), yield c.engine.close()), c.handleDisconnect(F, DisconnectReason.CLIENT_INITIATED), c.engine = void 0;
					} finally {
						z();
					}
				}();
			});
		}, this.onPageLeave = () => __awaiter(this, void 0, void 0, function* () {
			this.log.info("Page leave detected, disconnecting"), yield this.disconnect();
		}), this.startAudio = () => __awaiter(this, void 0, void 0, function* () {
			let c = [], F = getBrowser();
			if (F && F.os === "iOS") {
				let F = "livekit-dummy-audio-el", I = document.getElementById(F);
				if (!I) {
					I = document.createElement("audio"), I.id = F, I.autoplay = !0, I.hidden = !0;
					let c = getEmptyAudioStreamTrack();
					c.enabled = !0;
					let L = new MediaStream([c]);
					I.srcObject = L, document.addEventListener("visibilitychange", () => {
						I && (I.srcObject = document.hidden ? null : L, document.hidden || (this.log.debug("page visible again, triggering startAudio to resume playback and update playback status"), this.startAudio()));
					}), document.body.append(I), this.once(RoomEvent.Disconnected, () => {
						I?.remove(), I = null;
					});
				}
				c.push(I);
			}
			this.remoteParticipants.forEach((F) => {
				F.audioTrackPublications.forEach((F) => {
					F.track && F.track.attachedElements.forEach((F) => {
						c.push(F);
					});
				});
			});
			try {
				yield Promise.all([this.acquireAudioContext(), ...c.map((c) => (this.options.webAudioMix || (c.muted = !1), c.play()))]), this.handleAudioPlaybackStarted();
			} catch (c) {
				throw this.handleAudioPlaybackFailed(c), c;
			}
		}), this.startVideo = () => __awaiter(this, void 0, void 0, function* () {
			let c = [];
			for (let F of this.remoteParticipants.values()) F.videoTrackPublications.forEach((F) => {
				var I;
				(I = F.track) == null || I.attachedElements.forEach((F) => {
					c.includes(F) || c.push(F);
				});
			});
			yield Promise.all(c.map((c) => c.play())).then(() => {
				this.handleVideoPlaybackStarted();
			}).catch((c) => {
				c.name === "NotAllowedError" ? this.handleVideoPlaybackFailed() : this.log.warn("Resuming video playback failed, make sure you call `startVideo` directly in a user gesture handler");
			});
		}), this.handleRestarting = () => {
			this.clearConnectionReconcile(), this.isResuming = !1;
			for (let c of this.remoteParticipants.values()) this.handleParticipantDisconnected(c.identity, c);
			this.setAndEmitConnectionState(ConnectionState.Reconnecting) && this.emit(RoomEvent.Reconnecting);
		}, this.handleRestarted = () => {
			this.outgoingDataTrackManager.sfuWillRepublishTracks(), this.incomingDataTrackManager.resendSubscriptionUpdates();
		}, this.handleSignalRestarted = (c) => __awaiter(this, void 0, void 0, function* () {
			this.log.debug(`signal reconnected to server, region ${c.serverRegion}`, { region: c.serverRegion }), this.bufferedEvents = [], this.applyJoinResponse(c);
			try {
				yield this.localParticipant.republishAllTracks(void 0, !0);
			} catch (c) {
				this.log.error("error trying to re-publish tracks after reconnection", { error: c });
			}
			try {
				yield this.engine.waitForRestarted(), this.log.debug("fully reconnected to server", { region: c.serverRegion });
			} catch {
				return;
			}
			this.setAndEmitConnectionState(ConnectionState.Connected), this.emit(RoomEvent.Reconnected), this.registerConnectionReconcile(), this.emitBufferedEvents();
		}), this.handleParticipantUpdates = (c) => {
			for (let F of c) {
				if (F.identity === this.localParticipant.identity) {
					this.localParticipant.updateInfo(F);
					continue;
				}
				F.identity === "" && (F.identity = this.sidToIdentity.get(F.sid) ?? "");
				let c = this.remoteParticipants.get(F.identity);
				F.state === ParticipantInfo_State.DISCONNECTED ? this.handleParticipantDisconnected(F.identity, c, F.disconnectReason === DisconnectReason.UNKNOWN_REASON ? void 0 : F.disconnectReason) : this.getOrCreateParticipant(F.identity, F);
			}
			let F = new Map(c.filter((c) => c.identity !== this.localParticipant.identity).map((c) => [c.identity, c.dataTracks.map((c) => DataTrackInfo.from(c))]));
			this.incomingDataTrackManager.receiveSfuPublicationUpdates(F);
		}, this.handleActiveSpeakersUpdate = (c) => {
			let F = [], I = {};
			c.forEach((c) => {
				if (I[c.sid] = !0, c.sid === this.localParticipant.sid) this.localParticipant.audioLevel = c.level, this.localParticipant.setIsSpeaking(!0), F.push(this.localParticipant);
				else {
					let I = this.getRemoteParticipantBySid(c.sid);
					I && (I.audioLevel = c.level, I.setIsSpeaking(!0), F.push(I));
				}
			}), I[this.localParticipant.sid] || (this.localParticipant.audioLevel = 0, this.localParticipant.setIsSpeaking(!1)), this.remoteParticipants.forEach((c) => {
				I[c.sid] || (c.audioLevel = 0, c.setIsSpeaking(!1));
			}), this.activeSpeakers = F, this.emitWhenConnected(RoomEvent.ActiveSpeakersChanged, F);
		}, this.handleSpeakersChanged = (c) => {
			let F = /* @__PURE__ */ new Map();
			this.activeSpeakers.forEach((c) => {
				let I = this.remoteParticipants.get(c.identity);
				I && I.sid !== c.sid || F.set(c.sid, c);
			}), c.forEach((c) => {
				let I = this.getRemoteParticipantBySid(c.sid);
				c.sid === this.localParticipant.sid && (I = this.localParticipant), I && (I.audioLevel = c.level, I.setIsSpeaking(c.active), c.active ? F.set(c.sid, I) : F.delete(c.sid));
			});
			let I = Array.from(F.values());
			I.sort((c, F) => F.audioLevel - c.audioLevel), this.activeSpeakers = I, this.emitWhenConnected(RoomEvent.ActiveSpeakersChanged, I);
		}, this.handleStreamStateUpdate = (c) => {
			c.streamStates.forEach((c) => {
				let F = this.getRemoteParticipantBySid(c.participantSid);
				if (!F) return;
				let I = F.getTrackPublicationBySid(c.trackSid);
				if (!I || !I.track) return;
				let L = Track.streamStateFromProto(c.state), R = I.track.streamState;
				I.track.setStreamState(L), L !== R && (F.emit(ParticipantEvent.TrackStreamStateChanged, I, I.track.streamState), this.emitWhenConnected(RoomEvent.TrackStreamStateChanged, I, I.track.streamState, F));
			});
		}, this.handleSubscriptionPermissionUpdate = (c) => {
			let F = this.getRemoteParticipantBySid(c.participantSid);
			if (!F) return;
			let I = F.getTrackPublicationBySid(c.trackSid);
			I && I.setAllowed(c.allowed);
		}, this.handleSubscriptionError = (c) => {
			this.cancelPendingTrackAdded(c.trackSid);
			let F = Array.from(this.remoteParticipants.values()).find((F) => F.trackPublications.has(c.trackSid));
			if (!F) return;
			let I = F.getTrackPublicationBySid(c.trackSid);
			I && I.setSubscriptionError(c.err);
		}, this.handleDataPacket = (c, F) => {
			let I = this.remoteParticipants.get(c.participantIdentity);
			if (c.value.case === "user") this.handleUserPacket(I, c.value.value, c.kind, F, c.participantIdentity);
			else if (c.value.case === "transcription") this.handleTranscription(I, c.value.value);
			else if (c.value.case === "sipDtmf") this.handleSipDtmf(I, c.value.value);
			else if (c.value.case === "chatMessage") this.handleChatMessage(I, c.value.value);
			else if (c.value.case === "metrics") this.handleMetrics(c.value.value, I);
			else if (c.value.case === "streamHeader" || c.value.case === "streamChunk" || c.value.case === "streamTrailer") this.handleDataStream(c, F);
			else if (c.value.case === "rpcRequest") {
				let F = c.value.value;
				this.rpcServerManager.handleIncomingRpcRequest(c.participantIdentity, F);
			} else if (c.value.case === "rpcResponse") {
				let F = c.value.value;
				switch (F.value.case) {
					case "payload":
						this.rpcClientManager.handleIncomingRpcResponseSuccess(F.requestId, F.value.value);
						break;
					case "error":
						this.rpcClientManager.handleIncomingRpcResponseFailure(F.requestId, RpcError.fromProto(F.value.value));
						break;
					default:
						this.log.warn(`Unknown rpcResponse.value.case: ${F.value.case}`, this.logContext);
						break;
				}
			} else c.value.case === "rpcAck" && this.rpcClientManager.handleIncomingRpcAck(c.value.value.requestId);
		}, this.handleUserPacket = (c, F, I, L, R) => {
			this.emit(RoomEvent.DataReceived, F.payload, c, I, F.topic, L, R), c?.emit(ParticipantEvent.DataReceived, F.payload, I, L);
		}, this.handleSipDtmf = (c, F) => {
			this.emit(RoomEvent.SipDTMFReceived, F, c), c?.emit(ParticipantEvent.SipDTMFReceived, F);
		}, this.handleTranscription = (c, F) => {
			let I = F.transcribedParticipantIdentity === this.localParticipant.identity ? this.localParticipant : this.getParticipantByIdentity(F.transcribedParticipantIdentity), L = I?.trackPublications.get(F.trackId), R = extractTranscriptionSegments(F, this.transcriptionReceivedTimes);
			L?.emit(TrackEvent.TranscriptionReceived, R), I?.emit(ParticipantEvent.TranscriptionReceived, R, L), this.emit(RoomEvent.TranscriptionReceived, R, I, L);
		}, this.handleChatMessage = (c, F) => {
			let I = extractChatMessage(F);
			this.emit(RoomEvent.ChatMessage, I, c);
		}, this.handleMetrics = (c, F) => {
			this.emit(RoomEvent.MetricsReceived, c, F);
		}, this.handleDataStream = (c, F) => {
			this.incomingDataStreamManager.handleDataStreamPacket(c, F);
		}, this.bufferedSegments = /* @__PURE__ */ new Map(), this.handleAudioPlaybackStarted = () => {
			this.canPlaybackAudio || (this.audioEnabled = !0, this.emit(RoomEvent.AudioPlaybackStatusChanged, !0));
		}, this.handleAudioPlaybackFailed = (c) => {
			this.log.warn("could not playback audio", { error: c }), this.canPlaybackAudio && (this.audioEnabled = !1, this.emit(RoomEvent.AudioPlaybackStatusChanged, !1));
		}, this.handleVideoPlaybackStarted = () => {
			this.isVideoPlaybackBlocked && (this.isVideoPlaybackBlocked = !1, this.emit(RoomEvent.VideoPlaybackStatusChanged, !0));
		}, this.handleVideoPlaybackFailed = () => {
			this.isVideoPlaybackBlocked || (this.isVideoPlaybackBlocked = !0, this.emit(RoomEvent.VideoPlaybackStatusChanged, !1));
		}, this.handleDeviceChange = () => __awaiter(this, void 0, void 0, function* () {
			getBrowser()?.os !== "iOS" && (yield this.selectDefaultDevices()), this.emit(RoomEvent.MediaDevicesChanged);
		}), this.handleRoomUpdate = (c) => {
			let F = this.roomInfo;
			this.roomInfo = c, F && F.metadata !== c.metadata && this.emitWhenConnected(RoomEvent.RoomMetadataChanged, c.metadata), F?.activeRecording !== c.activeRecording && this.emitWhenConnected(RoomEvent.RecordingStatusChanged, c.activeRecording);
		}, this.handleConnectionQualityUpdate = (c) => {
			c.updates.forEach((c) => {
				if (c.participantSid === this.localParticipant.sid) {
					this.localParticipant.setConnectionQuality(c.quality);
					return;
				}
				let F = this.getRemoteParticipantBySid(c.participantSid);
				F && F.setConnectionQuality(c.quality);
			});
		}, this.getRemoteParticipantClientProtocol = (c) => this.remoteParticipants.get(c)?.clientProtocol ?? 0, this.getRemoteParticipantCapabilities = (c) => this.remoteParticipants.get(c)?.capabilities ?? [], this.getAllRemoteParticipantIdentities = () => Array.from(this.remoteParticipants.keys()), this.logWebRTCStats = () => __awaiter(this, void 0, void 0, function* () {
			let c = this.engine?.pcManager;
			if (c) try {
				let F = _slicedToArray(yield Promise.all([c.publisher.getStats(), c.subscriber?.getStats()]), 2), I = F[0], L = F[1], R = I && summarizeStatsReport(I), z = L && summarizeStatsReport(L);
				this.statsLog.info("webrtc stats", {
					publisher: R?.connection,
					subscriber: z?.connection,
					inbound: [...R?.inbound ?? [], ...z?.inbound ?? []],
					outbound: R?.outbound
				});
			} catch (c) {
				this.statsLog.debug("could not collect webrtc stats", { error: c });
			}
		}), this.onLocalParticipantMetadataChanged = (c) => {
			this.emit(RoomEvent.ParticipantMetadataChanged, c, this.localParticipant);
		}, this.onLocalParticipantNameChanged = (c) => {
			this.emit(RoomEvent.ParticipantNameChanged, c, this.localParticipant);
		}, this.onLocalAttributesChanged = (c) => {
			this.emit(RoomEvent.ParticipantAttributesChanged, c, this.localParticipant);
		}, this.onLocalTrackMuted = (c) => {
			this.emit(RoomEvent.TrackMuted, c, this.localParticipant);
		}, this.onLocalTrackUnmuted = (c) => {
			this.emit(RoomEvent.TrackUnmuted, c, this.localParticipant);
		}, this.onTrackProcessorUpdate = (c) => {
			var F;
			(F = c?.onPublish) == null || F.call(c, this);
		}, this.onLocalTrackPublished = (c) => __awaiter(this, void 0, void 0, function* () {
			var F, I, L, R;
			(F = c.track) == null || F.on(TrackEvent.TrackProcessorUpdate, this.onTrackProcessorUpdate), (I = c.track) == null || I.on(TrackEvent.Restarted, this.onLocalTrackRestarted), (R = (L = c.track?.getProcessor())?.onPublish) == null || R.call(L, this), this.emit(RoomEvent.LocalTrackPublished, c, this.localParticipant), isLocalAudioTrack(c.track) && (yield c.track.checkForSilence()) && this.emit(RoomEvent.LocalAudioSilenceDetected, c);
			let z = yield c.track?.getDeviceId(!1), B = sourceToKind(c.source);
			B && z && z !== this.localParticipant.activeDeviceMap.get(B) && (this.localParticipant.activeDeviceMap.set(B, z), this.emit(RoomEvent.ActiveDeviceChanged, B, z));
		}), this.onLocalTrackUnpublished = (c) => {
			var F, I;
			(F = c.track) == null || F.off(TrackEvent.TrackProcessorUpdate, this.onTrackProcessorUpdate), (I = c.track) == null || I.off(TrackEvent.Restarted, this.onLocalTrackRestarted), this.emit(RoomEvent.LocalTrackUnpublished, c, this.localParticipant);
		}, this.onLocalTrackRestarted = (c) => __awaiter(this, void 0, void 0, function* () {
			let F = yield c.getDeviceId(!1), I = sourceToKind(c.source);
			I && F && F !== this.localParticipant.activeDeviceMap.get(I) && (this.log.debug(`local track restarted, setting ${I} ${F} active`), this.localParticipant.activeDeviceMap.set(I, F), this.emit(RoomEvent.ActiveDeviceChanged, I, F));
		}), this.onLocalConnectionQualityChanged = (c) => {
			this.emit(RoomEvent.ConnectionQualityChanged, c, this.localParticipant);
		}, this.onMediaDevicesError = (c, F) => {
			this.emit(RoomEvent.MediaDevicesError, c, F);
		}, this.onLocalParticipantPermissionsChanged = (c) => {
			this.emit(RoomEvent.ParticipantPermissionsChanged, c, this.localParticipant);
		}, this.onLocalChatMessageSent = (c) => {
			this.emit(RoomEvent.ChatMessage, c, this.localParticipant);
		}, this.setMaxListeners(100), this.remoteParticipants = /* @__PURE__ */ new Map(), this.sidToIdentity = /* @__PURE__ */ new Map(), this.options = Object.assign(Object.assign({}, roomOptionDefaults), F), this.log = getLogger(this.options.loggerName ?? LoggerNames.Room, () => this.logContext), this.statsLog = getLogger(LoggerNames.Stats, () => this.logContext), this.transcriptionReceivedTimes = /* @__PURE__ */ new Map(), this.options.audioCaptureDefaults = Object.assign(Object.assign({}, audioDefaults), F?.audioCaptureDefaults), this.options.videoCaptureDefaults = Object.assign(Object.assign({}, videoDefaults), F?.videoCaptureDefaults), this.options.publishDefaults = Object.assign(Object.assign({}, publishDefaults), F?.publishDefaults), this.maybeCreateEngine(), this.incomingDataStreamManager = new IncomingDataStreamManager(this.options.dataStream?.maxPayloadByteLength), this.outgoingDataStreamManager = new OutgoingDataStreamManager(this.engine, this.log, this.getRemoteParticipantClientProtocol, this.getRemoteParticipantCapabilities, this.getAllRemoteParticipantIdentities), this.incomingDataTrackManager = new IncomingDataTrackManager({ e2eeManager: this.e2eeManager }), this.incomingDataTrackManager.on("sfuUpdateSubscription", (c) => {
			this.engine.client.sendUpdateDataSubscription(c.sid, c.subscribe);
		}).on("trackPublished", (c) => {
			var F;
			c.track.publisherIdentity !== this.localParticipant.identity && (this.emit(RoomEvent.DataTrackPublished, c.track), (F = this.remoteParticipants.get(c.track.publisherIdentity)) == null || F.addRemoteDataTrack(c.track));
		}).on("trackUnpublished", (c) => {
			var F;
			c.publisherIdentity !== this.localParticipant.identity && (this.emit(RoomEvent.DataTrackUnpublished, c.sid), (F = this.remoteParticipants.get(c.publisherIdentity)) == null || F.removeRemoteDataTrack(c.sid));
		}), this.outgoingDataTrackManager = new OutgoingDataTrackManager({ e2eeManager: this.e2eeManager }), this.outgoingDataTrackManager.on("sfuPublishRequest", (c) => {
			this.engine.client.sendPublishDataTrackRequest(c.handle, c.name, c.usesE2ee);
		}).on("sfuUnpublishRequest", (c) => {
			this.engine.client.sendUnPublishDataTrackRequest(c.handle);
		}).on("trackPublished", (c) => {
			this.emit(RoomEvent.LocalDataTrackPublished, c.track);
		}).on("trackUnpublished", (c) => {
			this.emit(RoomEvent.LocalDataTrackUnpublished, c.sid);
		}).on("packetAvailable", (c) => {
			let F = c.handle, I = c.bytes;
			this.engine.sendDataTrackFrame(I).finally(() => this.outgoingDataTrackManager.handlePacketSendComplete(F));
		}), this.registerRpcDataStreamHandler(), this.rpcClientManager = new RpcClientManager(this.log, this.outgoingDataStreamManager, this.getRemoteParticipantClientProtocol, () => this.engine?.serverVersion), this.rpcClientManager.on("sendDataPacket", (c) => {
			let F = c.packet;
			var I;
			(I = this.engine) == null || I.sendDataPacket(F, DataChannelKind.RELIABLE);
		}), this.rpcServerManager = new RpcServerManager(this.log, this.outgoingDataStreamManager, this.getRemoteParticipantClientProtocol), this.rpcServerManager.on("sendDataPacket", (c) => {
			let F = c.packet;
			var I;
			(I = this.engine) == null || I.sendDataPacket(F, DataChannelKind.RELIABLE);
		}), this.disconnectLock = new _(), this.localParticipant = new LocalParticipant("", "", this.engine, this.options, this.outgoingDataStreamManager, this.outgoingDataTrackManager, this.rpcClientManager, this.rpcServerManager), this.setupFrameMetadata(), (this.options.e2ee || this.options.encryption) && this.setupE2EE(), this.engine.e2eeManager = this.e2eeManager, this.incomingDataTrackManager.updateE2eeManager(this.e2eeManager ?? null), this.outgoingDataTrackManager.updateE2eeManager(this.e2eeManager ?? null), this.options.videoCaptureDefaults.deviceId && this.localParticipant.activeDeviceMap.set("videoinput", unwrapConstraint(this.options.videoCaptureDefaults.deviceId)), this.options.audioCaptureDefaults.deviceId && this.localParticipant.activeDeviceMap.set("audioinput", unwrapConstraint(this.options.audioCaptureDefaults.deviceId)), this.options.audioOutput?.deviceId && this.switchActiveDevice("audiooutput", unwrapConstraint(this.options.audioOutput.deviceId)).catch((c) => this.log.warn(`Could not set audio output: ${c.message}`)), isWeb()) {
			let F = new AbortController(), I;
			if (c.cleanupRegistry) {
				let L = new WeakRef(this);
				I = () => {
					let c = L.deref();
					c && c.handleDeviceChange();
				}, c.cleanupRegistry.register(this, () => {
					F.abort();
				});
			} else I = this.handleDeviceChange;
			(z = (L = navigator.mediaDevices)?.addEventListener) == null || z.call(L, "devicechange", I, { signal: F.signal });
		}
	}
	registerTextStreamHandler(c, F) {
		return this.incomingDataStreamManager.registerTextStreamHandler(c, F);
	}
	unregisterTextStreamHandler(c) {
		return this.incomingDataStreamManager.unregisterTextStreamHandler(c);
	}
	registerByteStreamHandler(c, F) {
		return this.incomingDataStreamManager.registerByteStreamHandler(c, F);
	}
	unregisterByteStreamHandler(c) {
		return this.incomingDataStreamManager.unregisterByteStreamHandler(c);
	}
	registerRpcMethod(c, F) {
		this.rpcServerManager.registerRpcMethod(c, F);
	}
	unregisterRpcMethod(c) {
		this.rpcServerManager.unregisterRpcMethod(c);
	}
	setE2EEEnabled(c) {
		return __awaiter(this, void 0, void 0, function* () {
			let F = yield this.e2eeStateMutex.lock();
			try {
				if (this.e2eeManager) this.isE2EEEnabled !== c && (yield this.localParticipant.setE2EEEnabled(c), this.localParticipant.identity !== "" && this.e2eeManager.setParticipantCryptorEnabled(c, this.localParticipant.identity));
				else throw Error("e2ee not configured, please set e2ee settings within the room options");
			} finally {
				F();
			}
		});
	}
	setupE2EE() {
		var c, F;
		let I = !!this.options.encryption, L = this.options.encryption || this.options.e2ee;
		L && ("e2eeManager" in L ? (this.e2eeManager = L.e2eeManager, this.e2eeManager.isDataChannelEncryptionEnabled = I) : this.e2eeManager = new E2EEManager(L, I), this.e2eeManager.on(EncryptionEvent.ParticipantEncryptionStatusChanged, (c, F) => {
			isLocalParticipant(F) && (this.isE2EEEnabled = c), this.emit(RoomEvent.ParticipantEncryptionStatusChanged, c, F);
		}), this.e2eeManager.on(EncryptionEvent.EncryptionError, (c, F) => {
			let I = F ? this.getParticipantByIdentity(F) : void 0;
			this.emit(RoomEvent.EncryptionError, c, I);
		}), (c = this.e2eeManager) == null || c.setup(this), (F = this.e2eeManager) == null || F.setupEngine(this.engine));
	}
	setupFrameMetadata() {
		this.frameMetadataManager = new FrameMetadataManager(this.options.frameMetadata ?? this.options.packetTrailer), this.frameMetadataManager.setup(this);
	}
	get logContext() {
		return {
			room: this.name,
			roomID: this.roomInfo?.sid,
			participant: this.localParticipant?.identity,
			participantID: this.localParticipant?.sid
		};
	}
	get isRecording() {
		return this.roomInfo?.activeRecording ?? !1;
	}
	getSid() {
		return this.state === ConnectionState.Disconnected ? TypedPromise.resolve("") : this.roomInfo && this.roomInfo.sid !== "" ? TypedPromise.resolve(this.roomInfo.sid) : new TypedPromise((c, F) => {
			let I = (F) => {
				F.sid !== "" && (this.engine.off(EngineEvent.RoomUpdate, I), c(F.sid));
			};
			this.engine.on(EngineEvent.RoomUpdate, I), this.once(RoomEvent.Disconnected, () => {
				this.engine.off(EngineEvent.RoomUpdate, I), F(new UnexpectedConnectionState("Room disconnected before room server id was available"));
			});
		});
	}
	get name() {
		return this.roomInfo?.name ?? "";
	}
	get metadata() {
		return this.roomInfo?.metadata;
	}
	get numParticipants() {
		return this.roomInfo?.numParticipants ?? 0;
	}
	get numPublishers() {
		return this.roomInfo?.numPublishers ?? 0;
	}
	maybeCreateEngine() {
		this.engine && (this.engine.isNewlyCreated || !this.engine.isClosed) || (this.engine = new RTCEngine(this.options), this.engine.e2eeManager = this.e2eeManager, this.engine.on(EngineEvent.ParticipantUpdate, this.handleParticipantUpdates).on(EngineEvent.RoomUpdate, this.handleRoomUpdate).on(EngineEvent.SpeakersChanged, this.handleSpeakersChanged).on(EngineEvent.StreamStateChanged, this.handleStreamStateUpdate).on(EngineEvent.ConnectionQualityUpdate, this.handleConnectionQualityUpdate).on(EngineEvent.SubscriptionError, this.handleSubscriptionError).on(EngineEvent.SubscriptionPermissionUpdate, this.handleSubscriptionPermissionUpdate).on(EngineEvent.MediaTrackAdded, (c, F, I) => {
			this.onTrackAdded(c, F, I);
		}).on(EngineEvent.Disconnected, (c) => {
			this.handleDisconnect(this.options.stopLocalTrackOnUnpublish, c);
		}).on(EngineEvent.ActiveSpeakersUpdate, this.handleActiveSpeakersUpdate).on(EngineEvent.DataPacketReceived, this.handleDataPacket).on(EngineEvent.Resuming, () => {
			this.clearConnectionReconcile(), this.isResuming = !0, this.log.debug("Resuming signal connection"), this.setAndEmitConnectionState(ConnectionState.SignalReconnecting) && this.emit(RoomEvent.SignalReconnecting);
		}).on(EngineEvent.Resumed, () => {
			this.registerConnectionReconcile(), this.isResuming = !1, this.log.debug("Resumed signal connection"), this.updateSubscriptions(), this.setAndEmitConnectionState(ConnectionState.Connected) && this.emit(RoomEvent.Reconnected), this.emitBufferedEvents();
		}).on(EngineEvent.SignalResumed, () => {
			(this.state === ConnectionState.Reconnecting || this.isResuming) && this.sendSyncState(), this.emitBufferedEvents();
		}).on(EngineEvent.Restarting, this.handleRestarting).on(EngineEvent.Restarted, this.handleRestarted).on(EngineEvent.SignalRestarted, this.handleSignalRestarted).on(EngineEvent.Offline, () => {
			this.setAndEmitConnectionState(ConnectionState.Reconnecting) && this.emit(RoomEvent.Reconnecting);
		}).on(EngineEvent.DCBufferStatusChanged, (c, F) => {
			this.emit(RoomEvent.DCBufferStatusChanged, c, F);
		}).on(EngineEvent.LocalTrackSubscribed, (c) => {
			this.handleLocalTrackSubscribed(c);
		}).on(EngineEvent.RoomMoved, (c) => {
			this.log.debug("room moved", c), c.room && this.handleRoomUpdate(c.room), this.remoteParticipants.forEach((c, F) => {
				this.handleParticipantDisconnected(F, c);
			}), this.emit(RoomEvent.Moved, c.room.name), c.participant ? this.handleParticipantUpdates([c.participant, ...c.otherParticipants]) : this.handleParticipantUpdates(c.otherParticipants);
		}).on(EngineEvent.PublishDataTrackResponse, (c) => {
			if (!c.info) {
				this.log.warn(`received PublishDataTrackResponse, but event.info was ${c.info}, so skipping.`);
				return;
			}
			this.outgoingDataTrackManager.receivedSfuPublishResponse(c.info.pubHandle, {
				type: "ok",
				data: {
					sid: c.info.sid,
					pubHandle: c.info.pubHandle,
					name: c.info.name,
					usesE2ee: c.info.encryption !== Encryption_Type.NONE
				}
			});
		}).on(EngineEvent.UnPublishDataTrackResponse, (c) => {
			if (!c.info) {
				this.log.warn(`received UnPublishDataTrackResponse, but event.info was ${c.info}, so skipping.`);
				return;
			}
			this.outgoingDataTrackManager.receivedSfuUnpublishResponse(c.info.pubHandle);
		}).on(EngineEvent.DataTrackSubscriberHandles, (c) => {
			let F = new Map(Object.entries(c.subHandles).map((c) => {
				let F = _slicedToArray(c, 2), I = F[0], L = F[1];
				return [parseInt(I, 10), L.trackSid];
			}));
			this.incomingDataTrackManager.receivedSfuSubscriberHandles(F);
		}).on(EngineEvent.DataTrackPacketReceived, (c) => {
			try {
				this.incomingDataTrackManager.packetReceived(c);
			} catch (c) {
				throw c;
			}
		}).on(EngineEvent.Joined, (c) => {
			let F = new Map(c.otherParticipants.map((c) => [c.identity, c.dataTracks.map((c) => DataTrackInfo.from(c))]));
			this.incomingDataTrackManager.receiveSfuPublicationUpdates(F);
		}).on(EngineEvent.TokenRefreshed, (c) => {
			var F;
			(F = this.regionUrlProvider) == null || F.updateToken(c);
		}).on(EngineEvent.ServerRegionsReported, (c) => {
			var F;
			(F = this.regionUrlProvider) == null || F.setServerReportedRegions({
				regionSettings: c,
				updatedAtInMs: Date.now(),
				maxAgeInMs: DEFAULT_MAX_AGE_MS
			});
		}).on(EngineEvent.RequestSubscribedCodecRefresh, () => {
			for (let c of this.localParticipant.videoTrackPublications.values()) isLocalVideoTrack(c.track) && c.track.refreshSubscribedCodecs();
		}), this.localParticipant && this.localParticipant.setupEngine(this.engine), this.e2eeManager && this.e2eeManager.setupEngine(this.engine), this.outgoingDataStreamManager && this.outgoingDataStreamManager.setupEngine(this.engine));
	}
	createRegionStrategy() {
		return {
			getNextUrl: (c) => __awaiter(this, void 0, void 0, function* () {
				return this.regionUrlProvider ? this.regionUrlProvider.getNextBestRegionUrl(c) : null;
			}),
			resetAttempts: () => this.regionUrlProvider?.resetAttempts()
		};
	}
	static getLocalDevices(c) {
		let F = arguments.length > 1 && arguments[1] !== void 0 ? arguments[1] : !0;
		return DeviceManager.getInstance().getDevices(c, F);
	}
	prepareConnection(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			if (this.state === ConnectionState.Disconnected) {
				this.log.debug(`prepareConnection to ${c}`);
				try {
					if (isCloud(new URL(c)) && F) {
						this.regionUrlProvider = new RegionUrlProvider(c, F);
						let I = yield this.regionUrlProvider.getNextBestRegionUrl();
						I && this.state === ConnectionState.Disconnected && (this.regionUrl = I, yield fetch(toHttpUrl(I), { method: "HEAD" }), this.log.debug(`prepared connection to ${I}`));
					} else yield fetch(toHttpUrl(c), { method: "HEAD" });
				} catch (c) {
					this.log.warn("could not prepare connection", { error: c });
				}
			}
		});
	}
	getParticipantByIdentity(c) {
		return this.localParticipant.identity === c ? this.localParticipant : this.remoteParticipants.get(c);
	}
	clearConnectionFutures() {
		this.connectFuture = void 0;
	}
	simulateScenario(c, F) {
		return __awaiter(this, void 0, void 0, function* () {
			let I = () => __awaiter(this, void 0, void 0, function* () {}), L;
			switch (c) {
				case "signal-reconnect":
					let R = typeof F == "number" ? F : 0;
					yield this.engine.client.handleOnClose("simulate disconnect", void 0, R);
					break;
				case "fail-on-v1-path":
					this.engine.failNextV1Path();
					break;
				case "speaker":
					L = new SimulateScenario({ scenario: {
						case: "speakerUpdate",
						value: 3
					} });
					break;
				case "node-failure":
					L = new SimulateScenario({ scenario: {
						case: "nodeFailure",
						value: !0
					} });
					break;
				case "server-leave":
					L = new SimulateScenario({ scenario: {
						case: "serverLeave",
						value: !0
					} });
					break;
				case "migration":
					L = new SimulateScenario({ scenario: {
						case: "migration",
						value: !0
					} });
					break;
				case "resume-reconnect":
					this.engine.failNext(), yield this.engine.client.handleOnClose("simulate resume-disconnect");
					break;
				case "disconnect-signal-on-resume":
					I = () => __awaiter(this, void 0, void 0, function* () {
						yield this.engine.client.handleOnClose("simulate resume-disconnect");
					}), L = new SimulateScenario({ scenario: {
						case: "disconnectSignalOnResume",
						value: !0
					} });
					break;
				case "disconnect-signal-on-resume-no-messages":
					I = () => __awaiter(this, void 0, void 0, function* () {
						yield this.engine.client.handleOnClose("simulate resume-disconnect");
					}), L = new SimulateScenario({ scenario: {
						case: "disconnectSignalOnResumeNoMessages",
						value: !0
					} });
					break;
				case "full-reconnect":
					this.engine.fullReconnectOnNext = !0, yield this.engine.client.handleOnClose("simulate full-reconnect");
					break;
				case "force-tcp":
				case "force-tls":
					L = new SimulateScenario({ scenario: {
						case: "switchCandidateProtocol",
						value: c === "force-tls" ? 2 : 1
					} }), I = () => __awaiter(this, void 0, void 0, function* () {
						let c = this.engine.client.onLeave;
						c && c(new LeaveRequest({
							reason: DisconnectReason.CLIENT_INITIATED,
							action: LeaveRequest_Action.RECONNECT
						}));
					});
					break;
				case "subscriber-bandwidth":
					if (F === void 0 || typeof F != "number") throw Error("subscriber-bandwidth requires a number as argument");
					L = new SimulateScenario({ scenario: {
						case: "subscriberBandwidth",
						value: numberToBigInt(F)
					} });
					break;
				case "leave-full-reconnect": L = new SimulateScenario({ scenario: {
					case: "leaveRequestFullReconnect",
					value: !0
				} });
			}
			L && (yield this.engine.client.sendSimulateScenario(L), yield I());
		});
	}
	get canPlaybackAudio() {
		return this.audioEnabled;
	}
	get canPlaybackVideo() {
		return !this.isVideoPlaybackBlocked;
	}
	getActiveDevice(c) {
		return this.localParticipant.activeDeviceMap.get(c);
	}
	switchActiveDevice(c, F) {
		return __awaiter(this, arguments, void 0, function(c, F) {
			var I = this;
			let L = arguments.length > 2 && arguments[2] !== void 0 ? arguments[2] : !0;
			return function* () {
				var R, z;
				let B = !0, V = !1, H = L ? { exact: F } : F;
				if (c === "audioinput") {
					V = I.localParticipant.audioTrackPublications.size === 0;
					let F = I.getActiveDevice(c) ?? I.options.audioCaptureDefaults.deviceId;
					I.options.audioCaptureDefaults.deviceId = H;
					let L = Array.from(I.localParticipant.audioTrackPublications.values()).filter((c) => c.source === Track.Source.Microphone);
					try {
						B = (yield Promise.all(L.map((c) => c.audioTrack?.setDeviceId(H)))).every((c) => c === !0);
					} catch (c) {
						throw I.options.audioCaptureDefaults.deviceId = F, c;
					}
					let R = L.some((c) => c.track?.isMuted ?? !1);
					B && R && (V = !0);
				} else if (c === "videoinput") {
					V = I.localParticipant.videoTrackPublications.size === 0;
					let F = I.getActiveDevice(c) ?? I.options.videoCaptureDefaults.deviceId;
					I.options.videoCaptureDefaults.deviceId = H;
					let L = Array.from(I.localParticipant.videoTrackPublications.values()).filter((c) => c.source === Track.Source.Camera);
					try {
						B = (yield Promise.all(L.map((c) => c.videoTrack?.setDeviceId(H)))).every((c) => c === !0);
					} catch (c) {
						throw I.options.videoCaptureDefaults.deviceId = F, c;
					}
					let R = L.some((c) => c.track?.isMuted ?? !1);
					B && R && (V = !0);
				} else if (c === "audiooutput") {
					if (V = !0, !supportsSetSinkId() && !I.options.webAudioMix || I.options.webAudioMix && I.audioContext && !("setSinkId" in I.audioContext)) throw Error("cannot switch audio output, the current browser does not support it");
					I.options.webAudioMix && (F = (yield DeviceManager.getInstance().normalizeDeviceId("audiooutput", F)) ?? ""), (z = I.options).audioOutput ?? (z.audioOutput = {});
					let L = I.getActiveDevice(c) ?? I.options.audioOutput.deviceId;
					I.options.audioOutput.deviceId = F;
					try {
						I.options.webAudioMix && ((R = I.audioContext) == null || R.setSinkId(F)), yield Promise.all(Array.from(I.remoteParticipants.values()).map((c) => c.setAudioOutput({ deviceId: F })));
					} catch (c) {
						throw I.options.audioOutput.deviceId = L, c;
					}
				}
				return V && (I.localParticipant.activeDeviceMap.set(c, F), I.emit(RoomEvent.ActiveDeviceChanged, c, F)), B;
			}();
		});
	}
	setupLocalParticipantEvents() {
		this.localParticipant.on(ParticipantEvent.ParticipantMetadataChanged, this.onLocalParticipantMetadataChanged).on(ParticipantEvent.ParticipantNameChanged, this.onLocalParticipantNameChanged).on(ParticipantEvent.AttributesChanged, this.onLocalAttributesChanged).on(ParticipantEvent.TrackMuted, this.onLocalTrackMuted).on(ParticipantEvent.TrackUnmuted, this.onLocalTrackUnmuted).on(ParticipantEvent.LocalTrackPublished, this.onLocalTrackPublished).on(ParticipantEvent.LocalTrackUnpublished, this.onLocalTrackUnpublished).on(ParticipantEvent.ConnectionQualityChanged, this.onLocalConnectionQualityChanged).on(ParticipantEvent.MediaDevicesError, this.onMediaDevicesError).on(ParticipantEvent.AudioStreamAcquired, this.startAudio).on(ParticipantEvent.ChatMessage, this.onLocalChatMessageSent).on(ParticipantEvent.ParticipantPermissionsChanged, this.onLocalParticipantPermissionsChanged);
	}
	recreateEngine(c) {
		let F = this.engine;
		c && F && !F.client.isDisconnected ? F.client.sendLeave().finally(() => F.close()) : F?.close(), this.engine = void 0, this.isResuming = !1, this.remoteParticipants.clear(), this.sidToIdentity.clear(), this.bufferedEvents = [], this.maybeCreateEngine();
	}
	onTrackAdded(c, F, I) {
		if ([ConnectionState.Connecting, ConnectionState.Reconnecting].includes(this.state)) {
			let L = extractTrackSid(c, F);
			this.log.debug("deferring on track for later", {
				mediaTrackId: c.id,
				mediaStreamId: F.id,
				tracksInStream: F.getTracks().map((c) => c.id)
			});
			let R = () => {
				z(), this.onTrackAdded(c, F, I);
			}, z = () => {
				if (this.off(RoomEvent.Reconnected, R), this.off(RoomEvent.Connected, R), this.off(RoomEvent.Disconnected, z), L) {
					let c = this.pendingTrackAddedCallbacks.get(L);
					c?.delete(z), c?.size === 0 && this.pendingTrackAddedCallbacks.delete(L);
				}
			};
			if (this.once(RoomEvent.Reconnected, R), this.once(RoomEvent.Connected, R), this.once(RoomEvent.Disconnected, z), L) {
				let c = this.pendingTrackAddedCallbacks.get(L) ?? /* @__PURE__ */ new Set();
				c.add(z), this.pendingTrackAddedCallbacks.set(L, c);
			}
			return;
		}
		if (this.state === ConnectionState.Disconnected) {
			this.log.warn("skipping incoming track after Room disconnected");
			return;
		}
		if (c.readyState === "ended") {
			this.log.debug("skipping incoming track as it already ended");
			return;
		}
		let L = unpackStreamId(F.id), R = L[0], z = L[1], B = extractTrackSid(c, F) ?? c.id;
		if (R === this.localParticipant.sid) {
			this.log.warn("tried to create RemoteParticipant for local participant");
			return;
		}
		let V = Array.from(this.remoteParticipants.values()).find((c) => c.sid === R);
		if (!V) {
			R.startsWith("PA") && this.log.error(`Tried to add a track for a participant, that's not present. Sid: ${R}`);
			return;
		}
		if (!B.startsWith("TR")) {
			let c = this.engine.getTrackIdForReceiver(I);
			if (!c) {
				this.log.error(`Tried to add a track whose 'sid' could not be found for a participant, that's not present. Sid: ${R}`);
				return;
			}
			B = c;
		}
		B.startsWith("TR") || this.log.warn(`Tried to add a track whose 'sid' could not be determined for a participant, that's not present. Sid: ${R}, streamId: ${z}, trackId: ${B}`, {
			remoteParticipantID: R,
			streamId: z,
			trackId: B
		});
		let H;
		this.options.adaptiveStream && (H = typeof this.options.adaptiveStream == "object" ? this.options.adaptiveStream : {});
		let U = V.addSubscribedMediaTrack(c, B, F, I, H);
		U?.isEncrypted && !this.e2eeManager && this.emit(RoomEvent.EncryptionError, Error(`Encrypted ${U.source} track received from participant ${V.sid}, but room does not have encryption enabled!`));
	}
	cancelPendingTrackAdded(c) {
		var F;
		(F = this.pendingTrackAddedCallbacks.get(c)) == null || F.forEach((c) => c());
	}
	handleLocalTrackSubscribed(c) {
		let F = () => this.localParticipant.getTrackPublications().find((F) => F.trackSid === c), I = F();
		if (I) {
			this.emitLocalTrackSubscribed(I);
			return;
		}
		this.log.debug("deferring LocalTrackSubscribed, publication not yet available", { subscribedSid: c });
		let L, R = (F) => {
			F.trackSid === c && (z(), this.emitLocalTrackSubscribed(F));
		}, z = () => {
			clearTimeout(L), this.localParticipant.off(ParticipantEvent.LocalTrackPublished, R), this.off(RoomEvent.Disconnected, z);
		};
		this.localParticipant.on(ParticipantEvent.LocalTrackPublished, R), this.once(RoomEvent.Disconnected, z), L = setTimeout(() => {
			z();
			let I = F();
			I ? this.emitLocalTrackSubscribed(I) : this.log.warn("could not find local track publication for LocalTrackSubscribed event after timeout", { subscribedSid: c });
		}, 1e4);
	}
	emitLocalTrackSubscribed(c) {
		this.localParticipant.emit(ParticipantEvent.LocalTrackSubscribed, c), this.emitWhenConnected(RoomEvent.LocalTrackSubscribed, c, this.localParticipant);
	}
	handleDisconnect() {
		let c = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : !0, F = arguments.length > 1 ? arguments[1] : void 0;
		var I, L;
		if (this.clearConnectionReconcile(), this.isResuming = !1, this.bufferedEvents = [], this.transcriptionReceivedTimes.clear(), this.incomingDataStreamManager.clearControllers(), this.incomingDataTrackManager.reset(), this.outgoingDataTrackManager.reset(), this.state !== ConnectionState.Disconnected) {
			this.regionUrl = void 0, this.regionUrlProvider && this.regionUrlProvider.notifyDisconnected();
			try {
				this.remoteParticipants.forEach((c) => {
					c.trackPublications.forEach((F) => {
						c.unpublishTrack(F.trackSid);
					});
				}), this.localParticipant.trackPublications.forEach((F) => {
					var I, L, R;
					F.track && this.localParticipant.unpublishTrack(F.track, c), c ? ((I = F.track) == null || I.detach(), (L = F.track) == null || L.stop()) : (R = F.track) == null || R.stopMonitor();
				}), this.localParticipant.off(ParticipantEvent.ParticipantMetadataChanged, this.onLocalParticipantMetadataChanged).off(ParticipantEvent.ParticipantNameChanged, this.onLocalParticipantNameChanged).off(ParticipantEvent.AttributesChanged, this.onLocalAttributesChanged).off(ParticipantEvent.TrackMuted, this.onLocalTrackMuted).off(ParticipantEvent.TrackUnmuted, this.onLocalTrackUnmuted).off(ParticipantEvent.LocalTrackPublished, this.onLocalTrackPublished).off(ParticipantEvent.LocalTrackUnpublished, this.onLocalTrackUnpublished).off(ParticipantEvent.ConnectionQualityChanged, this.onLocalConnectionQualityChanged).off(ParticipantEvent.MediaDevicesError, this.onMediaDevicesError).off(ParticipantEvent.AudioStreamAcquired, this.startAudio).off(ParticipantEvent.ChatMessage, this.onLocalChatMessageSent).off(ParticipantEvent.ParticipantPermissionsChanged, this.onLocalParticipantPermissionsChanged), this.localParticipant.trackPublications.clear(), this.localParticipant.videoTrackPublications.clear(), this.localParticipant.audioTrackPublications.clear(), this.remoteParticipants.clear(), this.sidToIdentity.clear(), this.activeSpeakers = [], this.audioContext && typeof this.options.webAudioMix == "boolean" && (this.audioContext.close(), this.audioContext = void 0), isWeb() && (window.removeEventListener("beforeunload", this.onPageLeave), window.removeEventListener("pagehide", this.onPageLeave), window.removeEventListener("freeze", this.onPageLeave), (L = (I = navigator.mediaDevices)?.removeEventListener) == null || L.call(I, "devicechange", this.handleDeviceChange));
			} finally {
				this.setAndEmitConnectionState(ConnectionState.Disconnected), this.emit(RoomEvent.Disconnected, F);
			}
		}
	}
	handleParticipantDisconnected(c, F, I) {
		this.remoteParticipants.delete(c), F && (this.incomingDataStreamManager.validateParticipantHasNoActiveDataStreams(c), this.incomingDataTrackManager.handleRemoteParticipantDisconnected(c), F.trackPublications.forEach((c) => {
			F.unpublishTrack(c.trackSid, !0);
		}), this.emit(RoomEvent.ParticipantDisconnected, F, I), F.setDisconnected(), this.rpcClientManager.handleParticipantDisconnected(F.identity));
	}
	selectDefaultDevices() {
		return __awaiter(this, void 0, void 0, function* () {
			let c = DeviceManager.getInstance().previousDevices, F = yield DeviceManager.getInstance().getDevices(void 0, !1), I = getBrowser();
			if (I?.name === "Chrome" && I.os !== "iOS") for (let I of F) {
				let F = c.find((c) => c.deviceId === I.deviceId);
				F && F.label !== "" && F.kind === I.kind && F.label !== I.label && this.getActiveDevice(I.kind) === "default" && this.emit(RoomEvent.ActiveDeviceChanged, I.kind, I.deviceId);
			}
			for (let I of [
				"audiooutput",
				"audioinput",
				"videoinput"
			]) {
				let L = kindToSource(I), R = this.localParticipant.getTrackPublication(L);
				if (R && R.track?.isUserProvided) continue;
				let z = F.filter((c) => c.kind === I), B = this.getActiveDevice(I);
				if (B === c.filter((c) => c.kind === I)[0]?.deviceId && z.length > 0 && z[0]?.deviceId !== B) {
					yield this.switchActiveDevice(I, z[0].deviceId);
					continue;
				}
				I === "audioinput" && !isSafariBased() || I === "videoinput" || z.length > 0 && !z.find((c) => c.deviceId === this.getActiveDevice(I)) && (I !== "audiooutput" || !isSafariBased()) && (yield this.switchActiveDevice(I, z[0].deviceId));
			}
		});
	}
	acquireAudioContext() {
		return __awaiter(this, void 0, void 0, function* () {
			if (typeof this.options.webAudioMix != "boolean" && this.options.webAudioMix.audioContext ? this.audioContext = this.options.webAudioMix.audioContext : (!this.audioContext || this.audioContext.state === "closed") && (this.audioContext = getNewAudioContext() ?? void 0), this.options.webAudioMix && this.remoteParticipants.forEach((c) => c.setAudioContext(this.audioContext)), this.localParticipant.setAudioContext(this.audioContext), this.audioContext && this.audioContext.state === "suspended") try {
				yield Promise.race([this.audioContext.resume(), sleep(200)]);
			} catch (c) {
				this.log.warn("Could not resume audio context", { error: c });
			}
			let c = this.audioContext?.state === "running";
			c !== this.canPlaybackAudio && (this.audioEnabled = c, this.emit(RoomEvent.AudioPlaybackStatusChanged, c));
		});
	}
	createParticipant(c, F) {
		let I;
		return I = F ? RemoteParticipant.fromParticipantInfo(this.engine.client, F, {
			loggerContextCb: () => this.logContext,
			loggerName: this.options.loggerName
		}, this.incomingDataTrackManager) : new RemoteParticipant(this.engine.client, "", c, void 0, void 0, void 0, {
			loggerContextCb: () => this.logContext,
			loggerName: this.options.loggerName
		}), this.options.webAudioMix && I.setAudioContext(this.audioContext), this.options.audioOutput?.deviceId && I.setAudioOutput(this.options.audioOutput).catch((c) => this.log.warn(`Could not set audio output: ${c.message}`)), I;
	}
	getOrCreateParticipant(c, F) {
		if (this.remoteParticipants.has(c)) {
			let I = this.remoteParticipants.get(c);
			return F && I.updateInfo(F) && this.sidToIdentity.set(F.sid, F.identity), I;
		}
		let I = this.createParticipant(c, F);
		return this.remoteParticipants.set(c, I), this.sidToIdentity.set(F.sid, F.identity), this.emitWhenConnected(RoomEvent.ParticipantConnected, I), I.on(ParticipantEvent.TrackPublished, (c) => {
			this.emitWhenConnected(RoomEvent.TrackPublished, c, I);
		}).on(ParticipantEvent.TrackSubscribed, (c, F) => {
			c.kind === Track.Kind.Audio ? (c.on(TrackEvent.AudioPlaybackStarted, this.handleAudioPlaybackStarted), c.on(TrackEvent.AudioPlaybackFailed, this.handleAudioPlaybackFailed)) : c.kind === Track.Kind.Video && (c.on(TrackEvent.VideoPlaybackFailed, this.handleVideoPlaybackFailed), c.on(TrackEvent.VideoPlaybackStarted, this.handleVideoPlaybackStarted)), this.emitWhenConnected(RoomEvent.TrackSubscribed, c, F, I);
		}).on(ParticipantEvent.TrackUnpublished, (c) => {
			this.cancelPendingTrackAdded(c.trackSid), this.emit(RoomEvent.TrackUnpublished, c, I);
		}).on(ParticipantEvent.TrackUnsubscribed, (c, F) => {
			this.emit(RoomEvent.TrackUnsubscribed, c, F, I);
		}).on(ParticipantEvent.TrackMuted, (c) => {
			this.emitWhenConnected(RoomEvent.TrackMuted, c, I);
		}).on(ParticipantEvent.TrackUnmuted, (c) => {
			this.emitWhenConnected(RoomEvent.TrackUnmuted, c, I);
		}).on(ParticipantEvent.ParticipantMetadataChanged, (c) => {
			this.emitWhenConnected(RoomEvent.ParticipantMetadataChanged, c, I);
		}).on(ParticipantEvent.ParticipantNameChanged, (c) => {
			this.emitWhenConnected(RoomEvent.ParticipantNameChanged, c, I);
		}).on(ParticipantEvent.AttributesChanged, (c) => {
			this.emitWhenConnected(RoomEvent.ParticipantAttributesChanged, c, I);
		}).on(ParticipantEvent.ConnectionQualityChanged, (c) => {
			this.emitWhenConnected(RoomEvent.ConnectionQualityChanged, c, I);
		}).on(ParticipantEvent.ParticipantPermissionsChanged, (c) => {
			this.emitWhenConnected(RoomEvent.ParticipantPermissionsChanged, c, I);
		}).on(ParticipantEvent.TrackSubscriptionStatusChanged, (c, F) => {
			this.emitWhenConnected(RoomEvent.TrackSubscriptionStatusChanged, c, F, I);
		}).on(ParticipantEvent.TrackSubscriptionFailed, (c, F) => {
			this.emit(RoomEvent.TrackSubscriptionFailed, c, I, F);
		}).on(ParticipantEvent.TrackSubscriptionPermissionChanged, (c, F) => {
			this.emitWhenConnected(RoomEvent.TrackSubscriptionPermissionChanged, c, F, I);
		}).on(ParticipantEvent.Active, () => {
			this.emitWhenConnected(RoomEvent.ParticipantActive, I), I.kind === ParticipantInfo_Kind.AGENT && this.localParticipant.setActiveAgent(I);
		}), F && I.updateInfo(F), I;
	}
	sendSyncState() {
		let c = Array.from(this.remoteParticipants.values()).reduce((c, F) => (c.push(...F.getTrackPublications()), c), []), F = this.localParticipant.getTrackPublications(), I = this.outgoingDataTrackManager.queryPublished();
		this.engine.sendSyncState(c, F, I);
	}
	updateSubscriptions() {
		for (let c of this.remoteParticipants.values()) for (let F of c.videoTrackPublications.values()) F.isSubscribed && isRemotePub(F) && F.emitTrackUpdate();
	}
	getRemoteParticipantBySid(c) {
		let F = this.sidToIdentity.get(c);
		if (F) return this.remoteParticipants.get(F);
	}
	getClientInfoCapabilities(c) {
		let F = [];
		return (isFrameMetadataSupported(c.frameMetadata ?? c.packetTrailer) || this.e2eeManager) && F.push(ClientInfo_Capability.CAP_PACKET_TRAILER), isDeflateRawCompressionSupported() && F.push(ClientInfo_Capability.CAP_COMPRESSION_DEFLATE_RAW), F;
	}
	registerRpcDataStreamHandler() {
		this.incomingDataStreamManager.registerTextStreamHandler(RPC_REQUEST_DATA_STREAM_TOPIC, (c, F) => __awaiter(this, [c, F], void 0, function(c, F) {
			var I = this;
			let L = F.identity;
			return function* () {
				let F = c.info.attributes ?? {};
				yield I.rpcServerManager.handleIncomingDataStream(c, L, F);
			}();
		})), this.incomingDataStreamManager.registerTextStreamHandler(RPC_RESPONSE_DATA_STREAM_TOPIC, (c, F) => __awaiter(this, [c, F], void 0, function(c, F) {
			var I = this;
			let L = F.identity;
			return function* () {
				let F = c.info.attributes ?? {};
				yield I.rpcClientManager.handleIncomingDataStream(c, L, F);
			}();
		}));
	}
	setStatsLogging(c) {
		c ? this.statsLogInterval ||= CriticalTimers.setInterval(() => {
			this.logWebRTCStats();
		}, STATS_LOG_FREQUENCY_MS) : this.statsLogInterval &&= (CriticalTimers.clearInterval(this.statsLogInterval), void 0);
	}
	registerConnectionReconcile() {
		this.clearConnectionReconcile();
		let c = 0;
		this.connectionReconcileInterval = CriticalTimers.setInterval(() => {
			!this.engine || this.engine.isClosed || !this.engine.verifyTransport() ? (c++, this.log.warn("detected connection state mismatch", {
				numFailures: c,
				engine: this.engine ? {
					closed: this.engine.isClosed,
					transportsConnectedOrConnecting: this.engine.verifyTransport()
				} : void 0
			}), c >= 3 && (this.clearConnectionReconcile(), this.engine && !this.engine.isClosed ? (this.log.warn("detected connection state mismatch, attempting full reconnect"), this.engine.reconnect()) : (this.recreateEngine(), this.handleDisconnect(this.options.stopLocalTrackOnUnpublish, DisconnectReason.STATE_MISMATCH)))) : c = 0;
		}, CONNECTION_RECONCILE_FREQUENCY_MS);
	}
	clearConnectionReconcile() {
		this.connectionReconcileInterval && CriticalTimers.clearInterval(this.connectionReconcileInterval);
	}
	setAndEmitConnectionState(c) {
		return c === this.state ? !1 : (this.log.info(`connection state changed: ${this.state} -> ${c}`), this.state = c, this.incomingDataStreamManager.setConnected(c === ConnectionState.Connected), this.setStatsLogging(c === ConnectionState.Connected), this.emit(RoomEvent.ConnectionStateChanged, this.state), !0);
	}
	emitBufferedEvents() {
		this.bufferedEvents.forEach((c) => {
			let F = _slicedToArray(c, 2), I = F[0], L = F[1];
			this.emit(I, ...L);
		}), this.bufferedEvents = [];
	}
	emitWhenConnected(c) {
		var F = [...arguments].slice(1);
		if (this.state === ConnectionState.Reconnecting || this.isResuming || !this.engine || this.engine.pendingReconnect) this.bufferedEvents.push([c, F]);
		else if (this.state === ConnectionState.Connected) return this.emit(c, ...F);
		return !1;
	}
	simulateParticipants(c) {
		return __awaiter(this, void 0, void 0, function* () {
			let F = Object.assign({
				audio: !0,
				video: !0,
				useRealTracks: !1
			}, c.publish), I = Object.assign({
				count: 9,
				audio: !1,
				video: !0,
				aspectRatios: [
					1.66,
					1.7,
					1.3
				]
			}, c.participants);
			if (this.handleDisconnect(), this.roomInfo = new Room$1({
				sid: "RM_SIMULATED",
				name: "simulated-room",
				emptyTimeout: 0,
				maxParticipants: 0,
				creationTime: protoInt64.parse((/* @__PURE__ */ new Date()).getTime()),
				metadata: "",
				numParticipants: 1,
				numPublishers: 1,
				turnPassword: "",
				enabledCodecs: [],
				activeRecording: !1
			}), this.localParticipant.updateInfo(new ParticipantInfo({
				identity: "simulated-local",
				name: "local-name"
			})), this.setupLocalParticipantEvents(), this.emit(RoomEvent.SignalConnected), this.emit(RoomEvent.Connected), this.setAndEmitConnectionState(ConnectionState.Connected), F.video) {
				let c = new LocalTrackPublication(Track.Kind.Video, new TrackInfo({
					source: TrackSource.CAMERA,
					sid: Math.floor(Math.random() * 1e4).toString(),
					type: TrackType.AUDIO,
					name: "video-dummy"
				}), new LocalVideoTrack(F.useRealTracks && window.navigator.mediaDevices?.getUserMedia ? (yield window.navigator.mediaDevices.getUserMedia({ video: !0 })).getVideoTracks()[0] : createDummyVideoStreamTrack(160 * (I.aspectRatios[0] ?? 1), 160, !0, !0), void 0, !1, {
					loggerName: this.options.loggerName,
					loggerContextCb: () => this.logContext
				}), {
					loggerName: this.options.loggerName,
					loggerContextCb: () => this.logContext
				});
				this.localParticipant.addTrackPublication(c), this.localParticipant.emit(ParticipantEvent.LocalTrackPublished, c);
			}
			if (F.audio) {
				let c = new LocalTrackPublication(Track.Kind.Audio, new TrackInfo({
					source: TrackSource.MICROPHONE,
					sid: Math.floor(Math.random() * 1e4).toString(),
					type: TrackType.AUDIO
				}), new LocalAudioTrack(F.useRealTracks && navigator.mediaDevices?.getUserMedia ? (yield navigator.mediaDevices.getUserMedia({ audio: !0 })).getAudioTracks()[0] : getEmptyAudioStreamTrack(), void 0, !1, this.audioContext, {
					loggerName: this.options.loggerName,
					loggerContextCb: () => this.logContext
				}), {
					loggerName: this.options.loggerName,
					loggerContextCb: () => this.logContext
				});
				this.localParticipant.addTrackPublication(c), this.localParticipant.emit(ParticipantEvent.LocalTrackPublished, c);
			}
			for (let c = 0; c < I.count - 1; c += 1) {
				let F = new ParticipantInfo({
					sid: Math.floor(Math.random() * 1e4).toString(),
					identity: `simulated-${c}`,
					state: ParticipantInfo_State.ACTIVE,
					tracks: [],
					joinedAt: protoInt64.parse(Date.now())
				}), L = this.getOrCreateParticipant(F.identity, F);
				if (I.video) {
					let R = createDummyVideoStreamTrack(160 * (I.aspectRatios[c % I.aspectRatios.length] ?? 1), 160, !1, !0), z = new TrackInfo({
						source: TrackSource.CAMERA,
						sid: Math.floor(Math.random() * 1e4).toString(),
						type: TrackType.AUDIO
					});
					L.addSubscribedMediaTrack(R, z.sid, new MediaStream([R]), new RTCRtpReceiver()), F.tracks = [...F.tracks, z];
				}
				if (I.audio) {
					let c = getEmptyAudioStreamTrack(), I = new TrackInfo({
						source: TrackSource.MICROPHONE,
						sid: Math.floor(Math.random() * 1e4).toString(),
						type: TrackType.AUDIO
					});
					L.addSubscribedMediaTrack(c, I.sid, new MediaStream([c]), new RTCRtpReceiver()), F.tracks = [...F.tracks, I];
				}
				L.updateInfo(F);
			}
		});
	}
	emit(c) {
		var F = [...arguments].slice(1);
		if (c !== RoomEvent.ActiveSpeakersChanged && c !== RoomEvent.TranscriptionReceived) {
			let I = mapArgs(F).filter((c) => c !== void 0);
			(c === RoomEvent.TrackSubscribed || c === RoomEvent.TrackUnsubscribed) && this.log.trace(`subscribe trace: ${c}`, {
				event: c,
				args: I
			}), this.log.debug(`room event ${c}`, {
				event: c,
				args: I
			});
		}
		return super.emit(c, ...F);
	}
};
Room.cleanupRegistry = typeof FinalizationRegistry < "u" && typeof WeakRef < "u" && new FinalizationRegistry((c) => {
	c();
});
function mapArgs(c) {
	return c.map((c) => {
		if (c) return Array.isArray(c) ? mapArgs(c) : typeof c == "object" ? "logContext" in c ? c.logContext : void 0 : c;
	});
}
var CheckStatus;
(function(c) {
	c[c.IDLE = 0] = "IDLE", c[c.RUNNING = 1] = "RUNNING", c[c.SKIPPED = 2] = "SKIPPED", c[c.SUCCESS = 3] = "SUCCESS", c[c.FAILED = 4] = "FAILED";
})(CheckStatus ||= {}), new TextEncoder(), new TextDecoder(), new TextDecoder("utf-8", { fatal: !0 });
var JOSEError = class extends Error {
	constructor(c, F) {
		var I;
		super(c, F), _defineProperty(this, "code", "ERR_JOSE_GENERIC"), this.name = this.constructor.name, (I = Error.captureStackTrace) == null || I.call(Error, this, this.constructor);
	}
};
_defineProperty(JOSEError, "code", "ERR_JOSE_GENERIC"), _defineProperty(class extends JOSEError {
	constructor(c, F) {
		let I = arguments.length > 2 && arguments[2] !== void 0 ? arguments[2] : "unspecified", L = arguments.length > 3 && arguments[3] !== void 0 ? arguments[3] : "unspecified";
		super(c, { cause: {
			claim: I,
			reason: L,
			payload: F
		} }), _defineProperty(this, "code", "ERR_JWT_CLAIM_VALIDATION_FAILED"), _defineProperty(this, "claim", void 0), _defineProperty(this, "reason", void 0), _defineProperty(this, "payload", void 0), this.claim = I, this.reason = L, this.payload = F;
	}
}, "code", "ERR_JWT_CLAIM_VALIDATION_FAILED"), _defineProperty(class extends JOSEError {
	constructor(c, F) {
		let I = arguments.length > 2 && arguments[2] !== void 0 ? arguments[2] : "unspecified", L = arguments.length > 3 && arguments[3] !== void 0 ? arguments[3] : "unspecified";
		super(c, { cause: {
			claim: I,
			reason: L,
			payload: F
		} }), _defineProperty(this, "code", "ERR_JWT_EXPIRED"), _defineProperty(this, "claim", void 0), _defineProperty(this, "reason", void 0), _defineProperty(this, "payload", void 0), this.claim = I, this.reason = L, this.payload = F;
	}
}, "code", "ERR_JWT_EXPIRED"), _defineProperty(class extends JOSEError {
	constructor() {
		super(...arguments), _defineProperty(this, "code", "ERR_JOSE_ALG_NOT_ALLOWED");
	}
}, "code", "ERR_JOSE_ALG_NOT_ALLOWED"), _defineProperty(class extends JOSEError {
	constructor() {
		super(...arguments), _defineProperty(this, "code", "ERR_JOSE_NOT_SUPPORTED");
	}
}, "code", "ERR_JOSE_NOT_SUPPORTED"), _defineProperty(class extends JOSEError {
	constructor() {
		let c = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : "decryption operation failed", F = arguments.length > 1 ? arguments[1] : void 0;
		super(c, F), _defineProperty(this, "code", "ERR_JWE_DECRYPTION_FAILED");
	}
}, "code", "ERR_JWE_DECRYPTION_FAILED"), _defineProperty(class extends JOSEError {
	constructor() {
		super(...arguments), _defineProperty(this, "code", "ERR_JWE_INVALID");
	}
}, "code", "ERR_JWE_INVALID"), _defineProperty(class extends JOSEError {
	constructor() {
		super(...arguments), _defineProperty(this, "code", "ERR_JWS_INVALID");
	}
}, "code", "ERR_JWS_INVALID"), _defineProperty(class extends JOSEError {
	constructor() {
		super(...arguments), _defineProperty(this, "code", "ERR_JWT_INVALID");
	}
}, "code", "ERR_JWT_INVALID"), _defineProperty(class extends JOSEError {
	constructor() {
		super(...arguments), _defineProperty(this, "code", "ERR_JWK_INVALID");
	}
}, "code", "ERR_JWK_INVALID"), _defineProperty(class extends JOSEError {
	constructor() {
		super(...arguments), _defineProperty(this, "code", "ERR_JWKS_INVALID");
	}
}, "code", "ERR_JWKS_INVALID"), _defineProperty(class extends JOSEError {
	constructor() {
		let c = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : "no applicable key found in the JSON Web Key Set", F = arguments.length > 1 ? arguments[1] : void 0;
		super(c, F), _defineProperty(this, "code", "ERR_JWKS_NO_MATCHING_KEY");
	}
}, "code", "ERR_JWKS_NO_MATCHING_KEY"), _defineProperty(class extends JOSEError {
	constructor() {
		let c = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : "multiple matching keys found in the JSON Web Key Set", F = arguments.length > 1 ? arguments[1] : void 0;
		super(c, F), _defineProperty(this, Symbol.asyncIterator, _wrapAsyncGenerator(function* () {})), _defineProperty(this, "code", "ERR_JWKS_MULTIPLE_MATCHING_KEYS");
	}
}, "code", "ERR_JWKS_MULTIPLE_MATCHING_KEYS"), _defineProperty(class extends JOSEError {
	constructor() {
		let c = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : "request timed out", F = arguments.length > 1 ? arguments[1] : void 0;
		super(c, F), _defineProperty(this, "code", "ERR_JWKS_TIMEOUT");
	}
}, "code", "ERR_JWKS_TIMEOUT"), _defineProperty(class extends JOSEError {
	constructor() {
		let c = arguments.length > 0 && arguments[0] !== void 0 ? arguments[0] : "signature verification failed", F = arguments.length > 1 ? arguments[1] : void 0;
		super(c, F), _defineProperty(this, "code", "ERR_JWS_SIGNATURE_VERIFICATION_FAILED");
	}
}, "code", "ERR_JWS_SIGNATURE_VERIFICATION_FAILED");
async function record() {
	window.recordingPhase = "PLAN";
	let c = window.location.pathname, F = await fetch(`${c}/plan`);
	if (!F.ok) throw Error("Recording authority unavailable");
	let I = await F.json(), L = {
		camera: Track.Source.Camera,
		microphone: Track.Source.Microphone,
		screen_share: Track.Source.ScreenShare
	}[I.source], R = Date.parse(I.deadline) - 600, z = new Room({
		adaptiveStream: !1,
		singlePeerConnection: !1,
		reconnectPolicy: { nextRetryDelayInMs: () => null }
	}), B, V, H, U = !1;
	try {
		let F = new Promise((c, F) => {
			z.on(RoomEvent.TrackSubscribed, (F, I) => {
				I.source === L && c(F);
			}), B = setTimeout(() => F(/* @__PURE__ */ Error("Source unavailable")), 8e3);
		}), W = new URL(c, window.location.origin);
		W.protocol = W.protocol === "https:" ? "wss:" : "ws:", window.recordingPhase = "CONNECT", await z.connect(W.toString(), "cookie-authenticated", {
			autoSubscribe: !0,
			maxRetries: 0,
			websocketTimeout: 5e3,
			peerConnectionTimeout: 5e3
		}), window.recordingPhase = "TRACK";
		let G = await F;
		if (B && clearTimeout(B), Date.now() + 1e3 >= R) throw Error("Recording window ended");
		G.kind === Track.Kind.Video && (H = document.createElement("video"), H.muted = !0, H.autoplay = !0, G.attach(H), document.body.append(H), await H.play()), window.recordingPhase = "CODEC";
		let K = I.source === "microphone" ? "audio/webm;codecs=opus" : "video/webm;codecs=vp8";
		if (!MediaRecorder.isTypeSupported(K)) throw Error("Codec unavailable");
		V = new MediaRecorder(new MediaStream([G.mediaStreamTrack]), {
			mimeType: K,
			videoBitsPerSecond: 512e3,
			audioBitsPerSecond: 32e3
		});
		let q = [], J = (/* @__PURE__ */ new Date()).toISOString(), Y = performance.now(), X = new Promise((c, F) => {
			V.ondataavailable = (c) => {
				c.data.size && q.push(c.data);
			}, V.onstop = () => c(), V.onerror = () => F(/* @__PURE__ */ Error("Recorder failed")), z.once(RoomEvent.Disconnected, () => {
				V?.state === "recording" && (U = !0, V.stop());
			}), G.mediaStreamTrack.addEventListener("ended", () => {
				V?.state === "recording" && (U = !0, V.stop());
			}, { once: !0 });
		});
		window.recordingPhase = "RECORD", V.start(), B = setTimeout(() => {
			V?.state === "recording" && V.stop();
		}, Math.max(0, R - Date.now())), await X;
		let Z = Math.floor(performance.now() - Y), Q = new Blob(q, { type: K });
		if (!Q.size || Q.size > 16 * 1024 * 1024 || Z < 500) throw Error("Recording size or duration invalid");
		if (window.recordingPhase = "UPLOAD", !(await fetch(`${c}/segment`, {
			method: "POST",
			body: Q,
			headers: {
				"X-Captured-At": J,
				"X-Elapsed-Ms": String(Z)
			}
		})).ok) throw Error("Private evidence commit failed");
		window.recordingOutcome = U ? "PARTIAL" : "COMPLETE";
	} finally {
		B && clearTimeout(B), V?.state === "recording" && V.stop(), await z.disconnect(), H?.remove();
	}
}
record().catch(() => {
	window.recordingOutcome = "FAILED";
});

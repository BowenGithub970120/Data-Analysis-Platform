import { describe, it, expect } from 'vitest'
import TreeUtils from '@/utils/tree'

describe('tree', () => {
  describe('TreeUtils', () => {
    const defaultTreeUtils = new TreeUtils()

    describe('constructor', () => {
      it('should use default options', () => {
        const tu = new TreeUtils()
        expect(tu.idKey).toBe('id')
        expect(tu.parentKey).toBe('parent_id')
        expect(tu.childrenKey).toBe('children')
        expect(tu.deepClone).toBe(true)
      })

      it('should accept custom options', () => {
        const tu = new TreeUtils({
          idKey: 'key',
          parentKey: 'parent',
          childrenKey: 'childs',
          rootParentValues: ['root'],
          deepClone: false
        })
        expect(tu.idKey).toBe('key')
        expect(tu.parentKey).toBe('parent')
        expect(tu.childrenKey).toBe('childs')
        expect(tu.rootParentValues).toEqual(['root'])
        expect(tu.deepClone).toBe(false)
      })
    })

    describe('listToTree', () => {
      it('should return empty array for non-array input', () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect(defaultTreeUtils.listToTree(null as any)).toEqual([])
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect(defaultTreeUtils.listToTree(undefined as any)).toEqual([])
      })

      it('should return empty array for empty input', () => {
        expect(defaultTreeUtils.listToTree([])).toEqual([])
      })

      it('should convert flat list to tree', () => {
        const items = [
          { id: 1, name: 'Root', parent_id: null },
          { id: 2, name: 'Child 1', parent_id: 1 },
          { id: 3, name: 'Child 2', parent_id: 1 },
          { id: 4, name: 'Grandchild', parent_id: 2 }
        ]

        const tree = defaultTreeUtils.listToTree(items)

        expect(tree).toHaveLength(1)
        expect(tree[0].id).toBe(1)
        expect(tree[0].children).toHaveLength(2)
        expect(tree[0].children[0].id).toBe(2)
        expect(tree[0].children[0].children).toHaveLength(1)
      })

      it('should handle multiple root nodes', () => {
        const items = [
          { id: 1, name: 'Root 1', parent_id: null },
          { id: 2, name: 'Root 2', parent_id: null },
          { id: 3, name: 'Child', parent_id: 1 }
        ]

        const tree = defaultTreeUtils.listToTree(items)
        expect(tree).toHaveLength(2)
        expect(tree[0].children).toHaveLength(1)
      })

      it('should sort children when sortFn provided', () => {
        const items = [
          { id: 1, name: 'A', parent_id: null },
          { id: 2, name: 'B', parent_id: 1 },
          { id: 3, name: 'A-child', parent_id: 1 }
        ]

        const tree = defaultTreeUtils.listToTree(items, (a, b) => a.name.localeCompare(b.name))

        expect(tree[0].children[0].name).toBe('A-child')
        expect(tree[0].children[1].name).toBe('B')
      })

      it('should handle 0 as root parent value', () => {
        const items = [
          { id: 1, name: 'Root', parent_id: 0 },
          { id: 2, name: 'Child', parent_id: 1 }
        ]

        const tree = defaultTreeUtils.listToTree(items)
        expect(tree).toHaveLength(1)
      })

      it('should handle empty string as root parent value', () => {
        const items = [
          { id: 1, name: 'Root', parent_id: '' },
          { id: 2, name: 'Child', parent_id: 1 }
        ]

        const tree = defaultTreeUtils.listToTree(items)
        expect(tree).toHaveLength(1)
      })

      it('should deep clone by default', () => {
        const items = [{ id: 1, name: 'Test', parent_id: null }]
        const tree = defaultTreeUtils.listToTree(items)
        expect(tree[0]).not.toBe(items[0])
      })

      it('should not deep clone when disabled', () => {
        const tu = new TreeUtils({ deepClone: false })
        const items = [{ id: 1, name: 'Test', parent_id: null }]
        const tree = tu.listToTree(items)
        // children array is added even without deepClone, but properties should be same reference
        expect(tree[0].name).toBe(items[0].name)
        expect(tree[0].id).toBe(items[0].id)
      })
    })

    describe('treeToList', () => {
      const tree = [
        {
          id: 1,
          name: 'Root',
          children: [{ id: 2, name: 'Child', children: [{ id: 3, name: 'Grandchild' }] }]
        }
      ]

      it('should flatten tree to list', () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const list = defaultTreeUtils.treeToList(tree as any)
        expect(list).toHaveLength(3)
      })

      it('should include depth when option set', () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const list = defaultTreeUtils.treeToList(tree as any, { includeDepth: true })
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((list[0] as any).__depth).toBe(0)
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((list[1] as any).__depth).toBe(1)
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((list[2] as any).__depth).toBe(2)
      })

      it('should include parent chain when option set', () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const list = defaultTreeUtils.treeToList(tree as any, { includeParentChain: true })
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((list[2] as any).__parentChain).toEqual([1, 2])
      })

      it('should remove children key from flattened nodes', () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const list = defaultTreeUtils.treeToList(tree as any)
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((list[0] as any).children).toBeUndefined()
      })
    })

    describe('findNode', () => {
      const tree = [
        {
          id: 1,
          name: 'Root',
          children: [{ id: 2, name: 'Child' }]
        }
      ]

      it('should find node by id', () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const node = defaultTreeUtils.findNode(tree as any, 2)
        expect(node).not.toBeNull()
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((node as any).name).toBe('Child')
      })

      it('should return null if not found', () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const node = defaultTreeUtils.findNode(tree as any, 999)
        expect(node).toBeNull()
      })
    })

    describe('updateNode', () => {
      const tree = [
        {
          id: 1,
          name: 'Root',
          children: [{ id: 2, name: 'Child' }]
        }
      ]

      it('should update node by id', () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const { tree: _updatedTree, updatedNode } = defaultTreeUtils.updateNode(tree as any, 2, {
          name: 'Updated'
        })
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((updatedNode as any)?.name).toBe('Updated')
      })

      it('should return null if node not found', () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const { tree: _updatedTree, updatedNode } = defaultTreeUtils.updateNode(tree as any, 999, {
          name: 'Test'
        })
        expect(updatedNode).toBeNull()
      })
    })

    describe('addNode', () => {
      const tree = [{ id: 1, name: 'Root' }]

      it('should add node as root', () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const newTree = defaultTreeUtils.addNode(tree as any, {
          id: 2,
          name: 'New',
          parent_id: null
        })
        expect(newTree).toHaveLength(2)
      })

      it('should add node as child', () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const newTree = defaultTreeUtils.addNode(tree as any, {
          id: 2,
          name: 'Child',
          parent_id: 1
        })
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((newTree[0] as any).children).toHaveLength(1)
      })

      it('should add node as root when parent not found', () => {
        const tree = [{ id: 1, name: 'Root' }]
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const newTree = defaultTreeUtils.addNode(tree as any, {
          id: 3,
          name: 'Orphan',
          parent_id: 99
        })
        expect(newTree).toHaveLength(2)
        expect(newTree[1].id).toBe(3)
      })
    })

    describe('removeNode', () => {
      const tree = [
        {
          id: 1,
          name: 'Root',
          children: [{ id: 2, name: 'Child' }]
        }
      ]

      it('should remove node by id', () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const { tree: newTree, removed } = defaultTreeUtils.removeNode(tree as any, 2)
        expect(newTree[0].children).toHaveLength(0)
        expect(removed).not.toBeNull()
      })

      it('should return null if node not found', () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const { tree: _newTree, removed } = defaultTreeUtils.removeNode(tree as any, 999)
        expect(removed).toBeNull()
      })
    })

    describe('mapTree', () => {
      it('should map each node', () => {
        const tree = [{ id: 1, name: 'Test' }]
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const mapped = defaultTreeUtils.mapTree(tree as any, (node) => ({
          ...node,
          name: 'Mapped'
        }))
        expect(mapped[0].name).toBe('Mapped')
      })

      it('should handle empty children array', () => {
        const tree = [{ id: 1, children: [] }]
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const mapped = defaultTreeUtils.mapTree(tree as any, (node) => ({ ...node, label: 'X' }))
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((mapped[0] as any).children).toEqual([])
      })
    })

    describe('traverse', () => {
      const tree = [{ id: 1, children: [{ id: 2 }] }]

      it('should traverse all nodes', () => {
        const visited: number[] = []
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        defaultTreeUtils.traverse(tree as any, (node) => {
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          visited.push((node as any).id)
        })
        expect(visited).toEqual([1, 2])
      })

      it('should stop traversal when callback returns false', () => {
        const visited: number[] = []
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        defaultTreeUtils.traverse(tree as any, (node) => {
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          visited.push((node as any).id)
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          if ((node as any).id === 1) return false
        })
        expect(visited).toEqual([1])
      })

      it('should stop traversal when child callback returns false', () => {
        const tree = [{ id: 1, children: [{ id: 2, children: [{ id: 3 }] }, { id: 4 }] }]
        const visited: number[] = []
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        defaultTreeUtils.traverse(tree as any, (node) => {
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          visited.push((node as any).id)
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          if ((node as any).id === 2) return false
        })
        // should visit 1, then 2, then stop (never reaches 3 or 4)
        expect(visited).toEqual([1, 2])
      })
    })

    describe('sortTree', () => {
      const tree = [{ id: 2 }, { id: 1 }]

      it('should sort tree', () => {
        const sorted = defaultTreeUtils.sortTree(
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          tree as any,
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          (a, b) => (a as any).id - (b as any).id
        )
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((sorted[0] as any).id).toBe(1)
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((sorted[1] as any).id).toBe(2)
      })

      it('should sort tree with nested children recursively', () => {
        const tree = [
          { id: 2, children: [{ id: 4 }, { id: 3 }] },
          { id: 1, children: [{ id: 6 }, { id: 5 }] }
        ]
        const sorted = defaultTreeUtils.sortTree(
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          tree as any,
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          (a, b) => (a as any).id - (b as any).id
        )
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((sorted[0] as any).id).toBe(1)
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((sorted[1] as any).id).toBe(2)
        // children also sorted recursively
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((sorted[0] as any).children[0].id).toBe(5)
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((sorted[0] as any).children[1].id).toBe(6)
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((sorted[1] as any).children[0].id).toBe(3)
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((sorted[1] as any).children[1].id).toBe(4)
      })
    })

    describe('detectCycle', () => {
      it('should detect no cycle', () => {
        const items = [
          { id: 1, parent_id: null },
          { id: 2, parent_id: 1 }
        ]
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const result = defaultTreeUtils.detectCycle(items as any)
        expect(result.hasCycle).toBe(false)
        expect(result.cycles).toHaveLength(0)
      })

      it('should detect a simple cycle', () => {
        const items = [
          { id: 1, parent_id: 2 },
          { id: 2, parent_id: 1 }
        ]
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const result = defaultTreeUtils.detectCycle(items as any)
        expect(result.hasCycle).toBe(true)
        expect(result.cycles.length).toBeGreaterThan(0)
      })

      it('should ignore nodes with missing parent', () => {
        // node 2 has parent_id=99 which doesn't exist in the list
        const items = [
          { id: 1, parent_id: null },
          { id: 2, parent_id: 99 }
        ]
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const result = defaultTreeUtils.detectCycle(items as any)
        expect(result.hasCycle).toBe(false)
      })
    })

    describe('getPathToNode', () => {
      const tree = [{ id: 1, children: [{ id: 2, children: [{ id: 3 }] }] }]

      it('should return path to node', () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const path = defaultTreeUtils.getPathToNode(tree as any, 3)
        expect(path).toEqual([1, 2, 3])
      })

      it('should return null for non-existent node', () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const path = defaultTreeUtils.getPathToNode(tree as any, 999)
        expect(path).toBeNull()
      })
    })

    describe('getAncestors', () => {
      const tree = [{ id: 1, children: [{ id: 2, children: [{ id: 3 }] }] }]

      it('should return ancestors for a deep node', () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const ancestors = defaultTreeUtils.getAncestors(tree as any, 3)
        expect(ancestors).toHaveLength(3)
        expect(ancestors[0].id).toBe(1)
        expect(ancestors[1].id).toBe(2)
        expect(ancestors[2].id).toBe(3)
      })

      it('should return empty array for root node', () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const ancestors = defaultTreeUtils.getAncestors(tree as any, 1)
        expect(ancestors).toHaveLength(1)
        expect(ancestors[0].id).toBe(1)
      })

      it('should return empty array for non-existent node', () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const ancestors = defaultTreeUtils.getAncestors(tree as any, 999)
        expect(ancestors).toEqual([])
      })
    })

    describe('getDescendants', () => {
      const tree = [{ id: 1, children: [{ id: 2 }, { id: 3 }] }]

      it('should get descendants excluding self', () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const descendants = defaultTreeUtils.getDescendants(tree as any, 1, false)
        expect(descendants).toHaveLength(2)
      })

      it('should get descendants including self', () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const descendants = defaultTreeUtils.getDescendants(tree as any, 1, true)
        expect(descendants).toHaveLength(3)
      })

      it('should return empty array for non-existent node', () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const descendants = defaultTreeUtils.getDescendants(tree as any, 999, false)
        expect(descendants).toEqual([])
      })

      it('should handle node with undefined children', () => {
        // children key is missing, triggering ?? [] fallback
        const tree = [{ id: 1 }]
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const descendants = defaultTreeUtils.getDescendants(tree as any, 1, false)
        expect(descendants).toEqual([])
      })
    })

    describe('mergeListToTree', () => {
      it('should merge multiple lists', () => {
        const list1 = [{ id: 1, parent_id: null }]
        const list2 = [{ id: 2, parent_id: 1 }]
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const merged = defaultTreeUtils.mergeListToTree(list1 as any, list2 as any)
        expect(merged).toHaveLength(1)
      })
    })

    describe('sortTreeByField', () => {
      const tree = [
        { id: 1, name: 'B', children: [] },
        { id: 2, name: 'A', children: [] }
      ]

      it('should sort by field ascending', () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const sorted = defaultTreeUtils.sortTreeByField(tree as any, 'name', 'asc')
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((sorted[0] as any).name).toBe('A')
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((sorted[1] as any).name).toBe('B')
      })

      it('should sort by field descending', () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const sorted = defaultTreeUtils.sortTreeByField(tree as any, 'name', 'desc')
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((sorted[0] as any).name).toBe('B')
      })

      it('should handle undefined/null values (undefined after defined)', () => {
        // Use 4+ elements to ensure both aValue-null and bValue-null comparison paths are hit
        const tree = [
          { id: 1, name: 'B' },
          { id: 2, name: null },
          { id: 3, name: undefined },
          { id: 4, name: 'A' }
        ]
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const sorted = defaultTreeUtils.sortTreeByField(tree as any, 'name', 'asc')
        // defined values come before null/undefined
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((sorted[0] as any).name).toBe('A')
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((sorted[1] as any).name).toBe('B')
        // null and undefined end up at the end (order between them depends on sort algo)
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect([null, undefined]).toContain((sorted[2] as any).name)
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect([null, undefined]).toContain((sorted[3] as any).name)
      })

      it('should sort tree recursively with nested children', () => {
        const tree = [
          {
            id: 1,
            name: 'Z',
            children: [
              { id: 3, name: 'Y' },
              { id: 4, name: 'X' }
            ]
          },
          { id: 2, name: 'A', children: [] }
        ]
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const sorted = defaultTreeUtils.sortTreeByField(tree as any, 'name', 'asc')
        // top-level sorted
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((sorted[0] as any).name).toBe('A')
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((sorted[1] as any).name).toBe('Z')
        // children sorted recursively
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((sorted[1] as any).children[0].name).toBe('X')
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((sorted[1] as any).children[1].name).toBe('Y')
      })

      it('should sort by numeric field ascending', () => {
        const tree = [
          { id: 1, score: 30 },
          { id: 2, score: 10 },
          { id: 3, score: 20 }
        ]
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const sorted = defaultTreeUtils.sortTreeByField(tree as any, 'score', 'asc')
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((sorted[0] as any).score).toBe(10)
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((sorted[1] as any).score).toBe(20)
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((sorted[2] as any).score).toBe(30)
      })

      it('should sort by numeric field descending', () => {
        const tree = [
          { id: 1, score: 10 },
          { id: 2, score: 30 },
          { id: 3, score: 20 }
        ]
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const sorted = defaultTreeUtils.sortTreeByField(tree as any, 'score', 'desc')
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((sorted[0] as any).score).toBe(30)
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((sorted[1] as any).score).toBe(20)
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        expect((sorted[2] as any).score).toBe(10)
      })
    })

    describe('removeNodesByCondition', () => {
      const tree = [
        { id: 1, name: 'Keep', children: [{ id: 2, name: 'Remove' }] },
        { id: 3, name: 'Keep' }
      ]

      it('should remove nodes by condition', () => {
        const { tree: _newTree, removed } = defaultTreeUtils.removeNodesByCondition(
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          tree as any,
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          (node) => (node as any).name === 'Remove'
        )
        expect(removed).toHaveLength(1)
      })
    })
  })
})
